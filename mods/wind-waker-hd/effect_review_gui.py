#!/usr/bin/env python3
"""Effect review GUI: step through the workstation haptic presets on the connected controller and note a verdict.

Run (repo root):  toolbox run -c haptics python3 mods/wind-waker-hd/effect_review_gui.py [--dry] [--dev /dev/hidrawN]

List = effects_review.tsv (run effects_review.py first); presets/engine = workstation (load_presets, open_sink,
HapticEngine; same calls as workstation/gui.py). Verdicts -> effects_review_notes.tsv (preset, layer, review,
notes, updated); layer "" = whole effect. Keys: Space play effect, Shift+Space play on top (keeps the running effect: priority/ducking test), L play selected layer, Up/Down move,
Esc release (held effects end), Shift+Esc hard stop, R repeat. Own code.
"""
from __future__ import annotations

import argparse, copy, csv, os, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO))

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QFormLayout, QHBoxLayout, QLabel,
                               QMainWindow, QPlainTextEdit, QPushButton, QSplitter, QTreeWidget,
                               QTreeWidgetItem, QVBoxLayout, QWidget)

from workstation import sc2026 as sc
from workstation.effects import load_presets
from workstation.engine import HapticEngine

TABLE = HERE / "effects_review.tsv"
NOTES = HERE / "effects_review_notes.tsv"
VERDICTS = ["To review", "OK", "Change", "Remove"]
INFO = [("description", "Description"), ("type", "Type"), ("signal", "Signal"), ("dur_s", "Duration s"),
        ("gain_db", "Gain dB"), ("envelope", "Envelope"), ("used_by_wwhd", "Used by WWHD"), ("origin", "Origin")]
REPEAT_GAP = 0.5  # s between repeats


def load_table():
    """preset -> list of layer rows (effects_review.tsv order)."""
    out = {}
    with TABLE.open() as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            out.setdefault(r["preset"], []).append(r)
    return out


def load_notes():
    if not NOTES.exists():
        return {}
    with NOTES.open() as fh:
        return {(r["preset"], r["layer"]): r for r in csv.DictReader(fh, delimiter="\t")}


def save_notes(notes):
    rows = [r for _, r in sorted(notes.items()) if r["review"] != "To review" or r["notes"]]
    with NOTES.open("w", newline="") as fh:
        w = csv.DictWriter(fh, ["preset", "layer", "review", "notes", "updated"], delimiter="\t",
                           lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def other_holders(dev):
    """(pid, name) of other processes with dev open (/proc scan)."""
    if not dev:
        return []
    real, me, out = os.path.realpath(dev), os.getpid(), []
    for pid in filter(str.isdigit, os.listdir("/proc")):
        if int(pid) == me:
            continue
        try:
            fds = os.listdir(f"/proc/{pid}/fd")
            if any(os.path.realpath(f"/proc/{pid}/fd/{f}") == real for f in fds):
                out.append((int(pid), Path(f"/proc/{pid}/comm").read_text().strip()))
        except OSError:
            continue
    return out


def is_held(preset):
    """Layer without dur = sustained until release: synth layers, and voice layers firing at a "rate"
    (rain_light_fw). Voice layers with fixed "at" times are one-shots. (Bug 2026-11-18: rate voices were
    released after 0.1 s -> ~1 click -> "no effect".)"""
    return any(L.get("dur") is None and (not L.get("voice") or L.get("rate")) for L in preset["layers"])


def voice_end(preset):
    """Time after the last firmware-voice trigger; one-shots are released then (engine keeps voice layers
    alive until release, like bridge.py's hold_s)."""
    return max([L.get("start", 0.0) + max(L.get("at") or [0.0]) for L in preset["layers"] if L.get("voice")],
               default=0.0) + 0.1


def solo(preset, i):
    """Preset with only layer i, starting at 0 (no sidechain: its key layer is not playing)."""
    p = copy.deepcopy(preset)
    L = p["layers"][i]
    L["start"] = 0.0
    L.pop("duck", None)
    p["layers"] = [L]
    return p


class Main(QMainWindow):
    def __init__(self, eng, presets, table, notes, sink_desc):
        super().__init__()
        self.e, self.presets, self.table, self.notes = eng, presets, table, notes
        self.inst = None          # playing EffectInst
        self.last = None          # (preset dict, label) for repeat
        self.repeat_at = None
        self.setWindowTitle(f"WWHD effect review — {sink_desc}")

        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Effect / layer", "Type", "Review"])
        self.tree.setColumnWidth(0, 230)
        for name, layers in table.items():
            top = QTreeWidgetItem([name, "held" if name in presets and is_held(presets[name]) else "", ""])
            top.setData(0, Qt.UserRole, (name, ""))
            for r in layers:
                ch = QTreeWidgetItem([f"  layer {r['layer']}", r["type"], ""])
                ch.setData(0, Qt.UserRole, (name, r["layer"]))
                top.addChild(ch)
            self.tree.addTopLevelItem(top)
            self.refresh_item(top)
            for k in range(top.childCount()):
                self.refresh_item(top.child(k))
        self.tree.currentItemChanged.connect(self.show_item)

        self.info = QLabel(wordWrap=True, textInteractionFlags=Qt.TextSelectableByMouse)
        self.info.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.verdict = QComboBox()
        self.verdict.addItems(VERDICTS)
        self.note = QPlainTextEdit(placeholderText="review notes (saved on change)")
        self.note.setMaximumHeight(110)
        self.verdict.currentTextChanged.connect(self.store)
        self.note.textChanged.connect(self.store)

        b_play, b_layer, b_rel, b_stop = (QPushButton(t) for t in
                                          ("Play effect (Space)", "Play layer (L)", "Release (Esc)", "Hard stop (Shift+Esc)"))
        b_play.clicked.connect(self.play_effect)
        b_layer.clicked.connect(self.play_layer)
        b_rel.clicked.connect(self.release)
        b_stop.clicked.connect(self.hard_stop)
        self.rep = QCheckBox("Repeat (R)")
        for w in (b_play, b_layer, b_rel, b_stop, self.rep):
            w.setFocusPolicy(Qt.NoFocus)
        buttons = QHBoxLayout()
        for w in (b_play, b_layer, b_rel, b_stop, self.rep):
            buttons.addWidget(w)

        form = QFormLayout()
        form.addRow("Review", self.verdict)
        form.addRow("Notes", self.note)
        self.status = QLabel()
        right = QVBoxLayout()
        right.addWidget(self.info, 1)
        right.addLayout(buttons)
        right.addLayout(form)
        right.addWidget(self.status)
        rw = QWidget()
        rw.setLayout(right)
        split = QSplitter()
        split.addWidget(self.tree)
        split.addWidget(rw)
        split.setSizes([380, 700])
        self.setCentralWidget(split)

        for key, fn in (("Space", self.play_effect), ("Shift+Space", self.play_on_top), ("L", self.play_layer), ("Escape", self.release),
                        ("Shift+Escape", self.hard_stop), ("R", self.rep.toggle)):
            sc_ = QShortcut(QKeySequence(key), self)
            sc_.setContext(Qt.WindowShortcut)
            sc_.activated.connect(fn)
        self.note.installEventFilter(self)  # typing in notes must not trigger the shortcuts
        self.tree.setCurrentItem(self.tree.topLevelItem(0))
        self.timer = QTimer(self, interval=50, timeout=self.tick)
        self.timer.start()

    # --- shortcuts vs. typing ---------------------------------------------------------
    def eventFilter(self, obj, ev):
        if obj is self.note and ev.type() == ev.Type.ShortcutOverride and ev.key() != Qt.Key_Escape:
            ev.accept()  # let the text box take Space/L/R
        return super().eventFilter(obj, ev)

    # --- selection / notes -----------------------------------------------------------
    def key(self, item=None):
        item = item or self.tree.currentItem()
        return item.data(0, Qt.UserRole) if item else None

    def refresh_item(self, item):
        r = self.notes.get(item.data(0, Qt.UserRole))
        item.setText(2, "" if not r or r["review"] == "To review" else r["review"])

    def show_item(self, item, _prev=None):
        if not item:
            return
        name, layer = self.key(item)
        rows = self.table[name]
        lines = [f"<b>{name}</b>" + (" — <i>held: plays until Esc</i>" if name in self.presets
                                     and is_held(self.presets[name]) else "")]
        if name not in self.presets:
            lines.append("<span style='color:#c33'>preset missing in workstation/presets</span>")
        for r in rows if not layer else [r for r in rows if r["layer"] == layer]:
            lines.append(f"<br><b>Layer {r['layer']}</b>")
            for k, lab in INFO:
                if r.get(k) and not (k in ("description", "used_by_wwhd", "origin") and r is not rows[0] and not layer):
                    lines.append(f"{lab}: {r[k]}")
        self.info.setText("<br>".join(lines))
        n = self.notes.get((name, layer), {})
        for w in (self.verdict, self.note):
            w.blockSignals(True)
        self.verdict.setCurrentText(n.get("review", "To review"))
        self.note.setPlainText(n.get("notes", ""))
        for w in (self.verdict, self.note):
            w.blockSignals(False)

    def store(self, *_):
        k = self.key()
        if not k:
            return
        self.notes[k] = {"preset": k[0], "layer": k[1], "review": self.verdict.currentText(),
                         "notes": self.note.toPlainText().strip(), "updated": time.strftime("%Y-%m-%d %H:%M")}
        save_notes(self.notes)
        self.refresh_item(self.tree.currentItem())

    # --- playback ------------------------------------------------------------------
    def start(self, preset, label, keep=False):
        if self.inst and not keep:
            self.inst.release()
        self.inst = self.e.play(preset)
        self.last = (preset, label)
        self.repeat_at = None
        self.playing = label
        self.release_at = None if is_held(preset) else time.monotonic() + voice_end(preset)

    def play_effect(self):
        k = self.key()
        if k and k[0] in self.presets:
            self.start(self.presets[k[0]], k[0])

    def play_on_top(self):
        k = self.key()
        if k and k[0] in self.presets:
            self.start(self.presets[k[0]], k[0] + " (on top)", keep=True)

    def play_layer(self):
        k = self.key()
        if not (k and k[0] in self.presets):
            return
        i = int(k[1] or 1) - 1
        self.start(solo(self.presets[k[0]], i), f"{k[0]} layer {i + 1}")

    def release(self):
        self.last = None  # stops repeat too
        self.e.release_all()

    def hard_stop(self):
        self.last = None
        self.e.stop_all()
        self.inst = None
        self.tick()

    def tick(self):
        now = time.monotonic()
        if self.inst and getattr(self, "release_at", None) and now >= self.release_at:
            self.inst.release()
            self.release_at = None
        if self.inst and self.inst.finished:
            self.inst = None
            if self.rep.isChecked() and self.last:
                self.repeat_at = now + REPEAT_GAP
        if self.repeat_at and now >= self.repeat_at and self.last and self.rep.isChecked():
            self.start(*self.last)
        sk = self.e.sink
        sent = len(getattr(sk, "reports", [])) if isinstance(sk, sc.LogSink) else self.e.grips.sent + self.e.pads.sent
        playing = getattr(self, "playing", "-") if self.inst else "-"
        st = " ".join(f"{k}={v}" for k, v in sorted(sk.status_counts.items())[:4])
        self.status.setText(f"playing: {playing} | effects {len(self.e.effects)} | sent {sent} | "
                            f"err {sk.errors} | 0x44 {st or '-'} | notes → {NOTES.name}")

    def closeEvent(self, ev):
        self.timer.stop()
        self.e.stop()
        self.e.sink.close()
        super().closeEvent(ev)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dev", help="/dev/hidrawN (default: auto)")
    ap.add_argument("--dry", action="store_true", help="no controller, log only")
    a = ap.parse_args(argv)
    sink = sc.open_sink(a.dev, dry=a.dry)
    path = getattr(sink, "path", None)
    others = other_holders(path)
    if others:
        print(f"note: {path} also open by " + ", ".join(f"{n} ({p})" for p, n in others)
              + " — Steam is fine; stop other haptics writers (bridge.py, measure) first.")
    eng = HapticEngine(sink)
    eng.start()
    app = QApplication(sys.argv[:1])
    w = Main(eng, load_presets(), load_table(), load_notes(), path or "dry run")
    w.resize(1100, 650)
    w.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())

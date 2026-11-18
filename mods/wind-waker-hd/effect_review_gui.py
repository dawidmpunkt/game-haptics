#!/usr/bin/env python3
"""Effect review GUI: step through the workstation haptic presets on the connected controller and note a verdict.

Run (repo root):  toolbox run -c haptics python3 mods/wind-waker-hd/effect_review_gui.py [--dry] [--dev /dev/hidrawN]

List = effects_review.tsv (run effects_review.py first); presets/engine = workstation (load_presets, open_sink,
HapticEngine; same calls as workstation/gui.py). Verdicts -> effects_review_notes.tsv (preset, layer, review,
notes, updated); layer "" = whole effect. Keys: Space play effect, Shift+Space play on top (keeps the running effect: priority/ducking test), L play selected layer, Up/Down move,
Esc release (held effects end), Shift+Esc hard stop, R repeat. Own code.
Layer panel (per effect): tick = layer plays, intensity (live), delay / phase / AM phase (next play; Repeat loops);
tuning line goes into the effect's note; "Write to preset" bakes it into the preset JSON (review_tuning.py).
"""
from __future__ import annotations

import argparse, copy, csv, os, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO))

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QFormLayout, QGridLayout, QHBoxLayout, QLabel,
                               QMainWindow, QMessageBox, QPlainTextEdit, QPushButton, QScrollArea, QSlider,
                               QSplitter, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

sys.path.insert(0, str(HERE))
import review_tuning as rt
from workstation import dsp, sc2026 as sc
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
        self.last = None          # (kind, name, layer index) for repeat (rebuilt -> picks up tuning)
        self.tune = {}            # preset -> review_tuning list (session)
        self.panel_name = None
        self.inst_name, self.inst_map = None, {}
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
        self.padcap = QCheckBox("Pad EQ low cap 140 Hz")  # A/B, VIBRATION_SOURCES.md §8 round 4 (default off)
        self.padcap.setChecked(bool(eng.s.eq_pad_low_cap_hz))
        self.padcap.toggled.connect(self.set_padcap)
        self.dist = QComboBox(toolTip="Play as a world source at this distance (bridge gain curve "
                                      "500/d, 0.15..1); \"floor\" presets also get duller + softer")
        for d in (500, 1000, 2000, 3000):
            self.dist.addItem(f"dist {d}", d)
        for w in (b_play, b_layer, b_rel, b_stop, self.rep, self.padcap, self.dist):
            w.setFocusPolicy(Qt.NoFocus)
        buttons = QHBoxLayout()
        for w in (b_play, b_layer, b_rel, b_stop, self.rep, self.padcap, self.dist):
            buttons.addWidget(w)

        form = QFormLayout()
        form.addRow("Review", self.verdict)
        form.addRow("Notes", self.note)
        self.status = QLabel()
        self.limlab = QLabel(toolTip="Peak limiter input per actuator since the last play, dB relative to the knee "
                                     "(linear below 0 dB). Red = the limiter bends the signal (distortion, "
                                     "content above 300 Hz).")
        self.tune_host = QWidget()
        self.tune_grid = QGridLayout(self.tune_host)
        scroll = QScrollArea(widgetResizable=True)
        scroll.setWidget(self.tune_host)
        scroll.setMaximumHeight(230)
        scroll.setFocusPolicy(Qt.NoFocus)
        right = QVBoxLayout()
        right.addWidget(self.info, 1)
        right.addWidget(QLabel("<b>Layers</b> — tick / intensity: live (re-ticking a firmware-voice layer: next play) · "
                               "delay / phase: next play (Repeat R loops)"))
        right.addWidget(scroll)
        right.addLayout(buttons)
        right.addLayout(form)
        right.addWidget(self.limlab)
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
        if name != self.panel_name:
            self.build_panel(name)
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
        d = self.dist.currentData()
        self.inst = self.e.play(preset, gain=min(1.0, max(0.15, 500.0 / max(d, 500.0))))  # = bridge curve
        self.repeat_at = None
        self.playing = label
        self.release_at = None if is_held(preset) else time.monotonic() + voice_end(preset)

    def tune_for(self, name):
        return self.tune.setdefault(name, rt.default_tune(self.presets[name]))

    def _play(self, kind, name, i=None):
        t = self.tune_for(name)
        if kind == "layer":
            tuned, m = rt.apply(self.presets[name], t, keep_all=True)
            pre, label, imap = solo(tuned, m[i]), f"{name} layer {i + 1}", {i: 0}
        else:
            pre, imap = rt.apply(self.presets[name], t, keep_off_pcm=True)
            label = name + (" (on top)" if kind == "top" else "")
        self.e.limiter_peaks(reset=True)
        self.start(pre, label, keep=kind == "top")
        self.inst_name, self.inst_map = name, imap
        for j in imap:
            if not t[j]["on"]:
                self.live(name, j)  # unticked = muted (live re-tick), also in solo
        self.last = (kind, name, i)

    def play_effect(self):
        k = self.key()
        if k and k[0] in self.presets:
            self._play("effect", k[0])

    def play_on_top(self):
        k = self.key()
        if k and k[0] in self.presets:
            self._play("top", k[0])

    def play_layer(self):
        k = self.key()
        if k and k[0] in self.presets:
            self._play("layer", k[0], int(k[1] or 1) - 1)

    def set_padcap(self, on):
        self.e.s.eq_pad_low_cap_hz = 140.0 if on else 0.0
        self.e.rebuild_eq()  # refits the PEQ (~0.2 s)

    # --- layer tuning panel ------------------------------------------------------------
    def build_panel(self, name):
        while self.tune_grid.count():
            w = self.tune_grid.takeAt(0).widget()
            if w:
                w.setParent(None)  # detach now (deleteLater alone leaves it visible until the event loop runs)
                w.deleteLater()
        self.panel_name = name
        if name not in self.presets:
            return
        P, t = self.presets[name], self.tune_for(name)
        for col, h in enumerate(("layer", "intensity", "", "delay", "", "phase", "", "AM phase", "")):
            self.tune_grid.addWidget(QLabel(f"<i>{h}</i>"), 0, col)

        def slider(lo, hi, v, fmt, cb):
            s_, lab = QSlider(Qt.Horizontal), QLabel()
            s_.setRange(lo, hi)
            s_.setValue(int(round(v)))
            s_.setFocusPolicy(Qt.NoFocus)
            s_.setMinimumWidth(90)
            lab.setText(fmt(s_.value()))
            lab.setMinimumWidth(48)
            s_.valueChanged.connect(lambda x: (lab.setText(fmt(x)), cb(x)))
            return s_, lab

        for i, L in enumerate(P["layers"]):
            r, ti = i + 1, t[i]
            cb = QCheckBox(f"L{i + 1} {L.get('gen') or L.get('voice')}")
            cb.setChecked(ti["on"])
            cb.setFocusPolicy(Qt.NoFocus)
            cb.toggled.connect(lambda on, i=i: self.set_tune(name, i, "on", on))
            self.tune_grid.addWidget(cb, r, 0)
            widgets = [slider(-20, 10, ti["gain_db"], lambda x: f"{x:+d} dB",
                              lambda x, i=i: self.set_tune(name, i, "gain_db", float(x))),
                       slider(0, 40, ti["delay_ms"] / 5, lambda x: f"+{5 * x} ms",
                              lambda x, i=i: self.set_tune(name, i, "delay_ms", 5.0 * x))]
            if rt.has_phase(L):
                ph = ti["phase"] if ti["phase"] is not None else L.get("p", {}).get("phase", 0.0)
                widgets.append(slider(0, 100, 100 * ph, lambda x: f"{x / 100:.2f}",
                                      lambda x, i=i: self.set_tune(name, i, "phase", x / 100)))
            else:
                widgets.append(None)
            if rt.has_am(L):
                ap = ti["am_phase"] if ti["am_phase"] is not None else L.get("p", {}).get("am_phase", 0.0)
                widgets.append(slider(0, 100, 100 * ap, lambda x: f"{x / 100:.2f}",
                                      lambda x, i=i: self.set_tune(name, i, "am_phase", x / 100)))
            for c, wl in enumerate(widgets):
                if wl:
                    self.tune_grid.addWidget(wl[0], r, 1 + 2 * c)
                    self.tune_grid.addWidget(wl[1], r, 2 + 2 * c)
        b_reset, b_write = QPushButton("Reset layers"), QPushButton("Write to preset")
        for b in (b_reset, b_write):
            b.setFocusPolicy(Qt.NoFocus)
        b_reset.clicked.connect(lambda: self.reset_tune(name))
        b_write.clicked.connect(lambda: self.write_tune(name))
        row = len(P["layers"]) + 1
        self.tune_grid.addWidget(b_reset, row, 0)
        self.tune_grid.addWidget(b_write, row, 1, 1, 3)

    def set_tune(self, name, i, k, v):
        self.tune_for(name)[i][k] = v
        if k in ("on", "gain_db"):
            self.live(name, i)
        self.tune_note(name)

    def live(self, name, i):
        """Intensity / mute on the running instance (PCM gain; voice layers via their spec gain_db)."""
        if not (self.inst and self.inst_name == name and i in self.inst_map):
            return
        t, base = self.tune_for(name)[i], self.presets[name]["layers"][i]
        db_ = base.get("gain_db", 0) + t["gain_db"]
        L = self.inst.layers[self.inst_map[i]]
        if L.voice:  # firmware voices: no "silent" gain -> stop / restore triggers
            L.spec["gain_db"] = db_
            L.voice_times = [x for x in base.get("at", [])] if t["on"] else []
            L.spec["rate"] = base.get("rate", 0) if t["on"] else 0
        else:
            L.gain = dsp.db(db_) if t["on"] else 0.0

    def tune_note(self, name, line=None, prefix="tuned:"):
        k = (name, "")
        n = self.notes.get(k) or {"preset": name, "layer": "", "review": "To review", "notes": ""}
        line = rt.note_line(self.tune_for(name)) if line is None else line
        text = rt.merge_note(n["notes"], line, prefix)
        if text == n["notes"]:
            return
        self.notes[k] = dict(n, notes=text, updated=time.strftime("%Y-%m-%d %H:%M"))
        save_notes(self.notes)
        if self.key() == k:
            self.note.blockSignals(True)
            self.note.setPlainText(text)
            self.note.blockSignals(False)
        for j in range(self.tree.topLevelItemCount()):
            if self.tree.topLevelItem(j).data(0, Qt.UserRole) == k:
                self.refresh_item(self.tree.topLevelItem(j))

    def reset_tune(self, name):
        self.tune[name] = rt.default_tune(self.presets[name])
        self.tune_note(name)
        if self.inst and self.inst_name == name:
            for i in self.inst_map:
                self.live(name, i)
        self.build_panel(name)

    def write_tune(self, name, confirm=True):
        line = rt.note_line(self.tune_for(name))
        if not line:
            return
        path = REPO / "workstation" / "presets" / f"{name}.json"
        if confirm and QMessageBox.question(self, "Write to preset", f"Write into {path.name}?\n{line}\n"
                                            "(unticked layers stay in the file)") != QMessageBox.Yes:
            return
        new = rt.write_preset(path, self.tune_for(name))
        new.setdefault("name", name)
        self.presets[name] = new
        for r in self.table.get(name, []):
            r["gain_db"] = new["layers"][int(r["layer"]) - 1].get("gain_db", "")
        stamp = f"written to preset {time.strftime('%Y-%m-%d %H:%M')}"
        self.tune_note(name, "")  # drop the tuned: line, keep a dated history line
        self.tune_note(name, f"{stamp}: {line[len('tuned: '):]}", prefix=stamp)
        self.tune[name] = rt.default_tune(new)
        self.build_panel(name)
        self.show_item(self.tree.currentItem())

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
            self._play(*self.last)
        self.limlab.setText(lim_text(self.e.limiter_peaks()))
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


LIM_NAMES = {"grip_l": "grip L", "grip_r": "grip R", "pad_l": "pad L", "pad_r": "pad R"}


def lim_text(peaks):
    """Limiter line for the GUI: per actuator peak vs. knee, red when over (bent)."""
    parts = []
    for a, n in LIM_NAMES.items():
        d = peaks.get(a)
        if d is None:
            parts.append(f"{n} –")
        elif d > 0:
            parts.append(f"<b style='color:#d33'>{n} +{d:.1f} dB over knee</b>")
        else:
            parts.append(f"{n} {d:.1f}")
    return "limiter peak since play (0 dB = knee): " + " · ".join(parts)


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

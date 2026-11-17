"""Haptics workstation GUI.

Run (toolbox):  toolbox run -c haptics python3 -m workstation.gui [--dry] [--dev /dev/hidrawN]
"""
from __future__ import annotations

import argparse
import json
import sys

import numpy as np

from PySide6.QtCore import QPointF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QFileDialog, QFormLayout, QHBoxLayout,
                               QLabel, QListWidget, QMainWindow, QPlainTextEdit, QPushButton, QSlider,
                               QVBoxLayout, QWidget)

from . import sc2026 as sc
from .effects import PRESET_DIR, load_presets
from .engine import HapticEngine, Settings
from .sc2026 import ACTUATORS, GL, GR, PL, PR

# user's layout: pads top, grips bottom
LAYOUT = {PL: (0.25, 0.25), PR: (0.75, 0.25), GL: (0.25, 0.75), GR: (0.75, 0.75)}
COLORS = {PL: "#21a36b", PR: "#21a36b", GL: "#3b8fe0", GR: "#3b8fe0"}
NAMES = {PL: "Trackpad L\nfine texture", PR: "Trackpad R\nfine texture",
         GL: "Grip L\nbody", GR: "Grip R\nbody"}


class Field(QWidget):
    """4 actuators + draggable position puck. x: -1..1, y: 0 palm .. 1 pad."""

    def __init__(self, engine: HapticEngine):
        super().__init__()
        self.e = engine
        self.setMinimumSize(380, 340)
        self.puck = (0.0, 0.5)
        self.override = False

    def to_px(self, fx, fy):
        return QPointF(fx * self.width(), fy * self.height())

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor("#16181c"))
        for a, (fx, fy) in LAYOUT.items():
            c = self.to_px(fx, fy)
            lvl = min(1.0, self.e.levels[a] * 4)
            r = 14 + 46 * lvl
            col = QColor(COLORS[a])
            col.setAlpha(70 + int(185 * lvl))
            p.setBrush(col)
            p.setPen(Qt.NoPen)
            p.drawEllipse(c, r, r)
            p.setPen(QColor("#d0d4da"))
            p.drawText(int(c.x()) - 60, int(c.y()) + 70, 120, 34, Qt.AlignHCenter, NAMES[a])
        if self.override:
            x, y = self.puck
            c = self.to_px(0.25 + (x + 1) / 4, 0.75 - y * 0.5)
            p.setPen(QPen(QColor("#ffcc33"), 2))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(c, 10, 10)

    def _set(self, ev):
        fx, fy = ev.position().x() / self.width(), ev.position().y() / self.height()
        x = max(-1, min(1, (fx - 0.25) * 4 - 1))
        y = max(0, min(1, (0.75 - fy) / 0.5))
        self.puck = (x, y)
        if self.override:
            self.e.s.pos_override = self.puck
        self.update()

    mousePressEvent = _set
    mouseMoveEvent = _set


def slider(lo, hi, val, cb, scale=1.0):
    s = QSlider(Qt.Horizontal)
    s.setRange(lo, hi)
    s.setValue(val)
    s.valueChanged.connect(lambda v: cb(v * scale))
    return s


class Main(QMainWindow):
    def __init__(self, engine: HapticEngine, sink_desc: str):
        super().__init__()
        self.e = engine
        self.setWindowTitle(f"Haptics Workstation · {sink_desc}")
        self.presets = load_presets()
        root = QWidget()
        lay = QHBoxLayout(root)

        # left: presets + transport
        left = QVBoxLayout()
        self.list = QListWidget()
        self.list.addItems(self.presets.keys())
        self.list.currentTextChanged.connect(self.show_preset)
        self.list.itemDoubleClicked.connect(lambda _: self.play())
        left.addWidget(QLabel("Presets (double-click = play)"))
        left.addWidget(self.list)
        for txt, fn in (("Play", self.play), ("Release (end loops)", self.e.release_all),
                        ("Stop all", self.e.stop_all), ("Re-arm streams", self.e.arm)):
            b = QPushButton(txt)
            b.clicked.connect(fn)
            left.addWidget(b)
        lay.addLayout(left, 1)

        # center: field + controls
        mid = QVBoxLayout()
        self.field = Field(engine)
        mid.addWidget(self.field, 3)
        form = QFormLayout()
        s = self.e.s
        form.addRow("Drive (game state)", slider(0, 100, int(s.drive * 100), lambda v: setattr(s, "drive", v), 0.01))
        form.addRow("Master dB", slider(-30, 12, int(s.master_db), lambda v: setattr(s, "master_db", v)))
        form.addRow("Queue ms (latency)", slider(5, 120, int(s.queue_ms), lambda v: setattr(s, "queue_ms", v)))
        form.addRow("Voice delay ms", slider(0, 150, int(s.voice_delay_ms), lambda v: setattr(s, "voice_delay_ms", v)))
        ov = QCheckBox("Manual position (drag in field)")
        ov.toggled.connect(self.toggle_override)
        form.addRow(ov)
        for label, attr in (("Grip PCM", "grips_pcm"), ("Pad PCM (A/B)", "pads_pcm"),
                            ("Firmware voices (A/B layering)", "voices"), ("Spatial (A/B 4-act)", "spatial")):
            cb = QCheckBox(label)
            cb.setChecked(getattr(s, attr))
            cb.toggled.connect(lambda v, a=attr: (setattr(s, a, v), self.e.arm() if a.endswith("pcm") else None))
            form.addRow(cb)
        eqc = QCheckBox("EQ from LDV (A/B, level-matched)")
        eqc.setChecked(s.eq)
        eqc.toggled.connect(lambda v: setattr(s, "eq", v))
        form.addRow(eqc)
        eqd = slider(0, 100, int(s.eq_depth * 100), lambda v: None)
        eqd.setToolTip("0 = off, 100 % = flat velocity (cuts grip rumble band ~24 dB)")
        eqd.sliderReleased.connect(lambda: (setattr(s, "eq_depth", eqd.value() / 100), self.e.rebuild_eq()))
        form.addRow("EQ depth % (release = refit)", eqd)
        eql = QComboBox()
        eql.addItems(["-18", "-12", "-6", "0"])
        eql.setCurrentText(str(s.eq_level))
        eql.currentTextChanged.connect(lambda v: (setattr(s, "eq_level", int(v)), self.e.rebuild_eq()))
        form.addRow("EQ curve from level (dB)", eql)
        mrow = QHBoxLayout()
        for a in ACTUATORS:
            cb = QCheckBox(a)
            cb.setChecked(True)
            cb.toggled.connect(lambda v, a=a: s.mask.__setitem__(a, v))
            mrow.addWidget(cb)
        form.addRow("Actuators", mrow)
        self.trig = QComboBox()
        self.trig.addItems(["off", "R trigger", "L trigger"])
        form.addRow("Drive ← trigger (untested)", self.trig)
        self.trig_release = QCheckBox("Trigger release → play bow_release")
        form.addRow(self.trig_release)
        self._trig_prev = 0.0
        pr = QComboBox()
        pr.addItems(["0x89", "0x87"])
        pr.currentTextChanged.connect(lambda v: setattr(s, "pad_report", v))
        form.addRow("Pad push report", pr)
        mid.addLayout(form, 2)
        self.status = QLabel()
        self.status.setStyleSheet("font-family: monospace")
        mid.addWidget(self.status)
        lay.addLayout(mid, 2)

        # right: preset editor
        right = QVBoxLayout()
        right.addWidget(QLabel("Preset JSON (edit → Apply)"))
        self.edit = QPlainTextEdit()
        self.edit.setStyleSheet("font-family: monospace")
        right.addWidget(self.edit)
        b1, b2 = QPushButton("Apply + play"), QPushButton("Save as…")
        b1.clicked.connect(self.apply)
        b2.clicked.connect(self.save)
        right.addWidget(b1)
        right.addWidget(b2)
        lay.addLayout(right, 2)

        self.setCentralWidget(root)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(33)
        if self.presets:
            self.list.setCurrentRow(0)

    def toggle_override(self, v):
        self.field.override = v
        self.e.s.pos_override = self.field.puck if v else None

    def show_preset(self, name):
        if name in self.presets:
            self.edit.setPlainText(json.dumps(self.presets[name], indent=1))

    def play(self):
        name = self.list.currentItem().text() if self.list.currentItem() else None
        if name:
            self.e.play(self.presets[name])

    def apply(self):
        try:
            p = json.loads(self.edit.toPlainText())
        except json.JSONDecodeError as ex:
            self.status.setText(f"JSON error: {ex}")
            return
        name = self.list.currentItem().text()
        self.presets[name] = p
        self.e.play(p)

    def save(self):
        fn, _ = QFileDialog.getSaveFileName(self, "Save preset", str(PRESET_DIR), "*.json")
        if fn:
            open(fn, "w").write(self.edit.toPlainText())
            self.presets = load_presets()
            self.list.clear()
            self.list.addItems(self.presets.keys())

    def tick(self):
        self.field.update()
        mode = self.trig.currentIndex()
        if mode:
            v = self.e.sink.trigger["r" if mode == 1 else "l"]
            self.e.s.drive = v
            if self.trig_release.isChecked() and self._trig_prev > 0.6 and v < 0.2 and "bow_release" in self.presets:
                self.e.play(self.presets["bow_release"])
            self._trig_prev = v
        sk = self.e.sink
        st = " ".join(f"{k}={v}" for k, v in sorted(sk.status_counts.items())[:8])
        self.status.setText(
            f"link={sk.link} grip {self.e.grip_rate} Hz sent={self.e.grips.sent} under={self.e.grips.underruns} | "
            f"pad {self.e.pad_rate} Hz sent={self.e.pads.sent} | effects={len(self.e.effects)} "
            f"voices={len(self.e.voice_log)} err={sk.errors}\n"
            f"EQ {'on' if self.e.s.eq else 'off'} depth={self.e.s.eq_depth:.0%} makeup "
            + " ".join(f"{a}={20 * np.log10(g):+.1f}" for a, g in (self.e.eq.gain.items() if self.e.eq else []))
            + f" | pad clock {self.e.pad_rate_eff:.1f} Hz | pad push {'per pad (patched fw)' if getattr(sk, 'pr_fixed', False) else 'mono (stock fw)'}"
            + f"\n0x44: {st or '-'}")

    def closeEvent(self, ev):
        self.e.stop()
        self.e.sink.close()
        super().closeEvent(ev)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--dev", help="/dev/hidrawN (default: auto)")
    ap.add_argument("--dry", action="store_true", help="no controller, log only")
    ap.add_argument("--grip-rate", type=int, choices=[8000, 4000, 2000, 1000])
    ap.add_argument("--pad-rate", type=int, choices=[0, 4000, 2000, 1000])
    ap.add_argument("--pad64", action="store_true", help="pad all reports to 64 bytes")
    a = ap.parse_args(argv)
    sink = sc.open_sink(a.dev, a.dry, a.pad64)
    eng = HapticEngine(sink, Settings(), grip_rate=a.grip_rate, pad_rate=a.pad_rate)
    eng.start()
    app = QApplication(sys.argv[:1])
    w = Main(eng, getattr(sink, "path", "dry run"))
    w.resize(1280, 720)
    w.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())

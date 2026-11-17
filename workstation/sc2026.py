"""Steam Controller (2026) haptics protocol + hidraw I/O.

Protocol facts: devices/steam-controller-2026/RESEARCH.md (§2, §7).
This module is the ONLY place that translates actuator orderings.
"""
from __future__ import annotations

import glob
import os
import struct
import threading
import time
from dataclasses import dataclass, field

VID = 0x28DE
PIDS = {0x1302: "usb", 0x1303: "bt", 0x1304: "puck", 0x1305: "puck"}

# Logical actuators used everywhere else in the workstation.
GL, GR, PL, PR = "grip_l", "grip_r", "pad_l", "pad_r"
ACTUATORS = (GL, GR, PL, PR)
GRIPS, PADS = (GL, GR), (PL, PR)

# Pad clock runs ×0.9765625 (≈ 3906.25 Hz instead of 4000; 1 MHz/256). LDV 2026-10: PCM and
# fw tones on the pads play 2.34 % low; grips exact. → pace pad PCM at rate*PAD_CLOCK,
# request pad tone frequencies ÷ PAD_CLOCK. See measurements/ldv/LDV_EQ.md.
PAD_CLOCK = 0.9765625


def _pad_f(side: str, f: float) -> int:
    return int(round(f / PAD_CLOCK)) if side in (PL, PR, "pads") else int(f)

# --- the four orderings (RESEARCH.md §7) -----------------------------------
# 0x83 / 0x84 / 0x85 "side"
SIDE_TONE = {PL: 0, PR: 1, "pads": 2, GL: 3, GR: 4, "grips": 5}
# 0x81 pulse: pads swapped
SIDE_PULSE = {PR: 0, PL: 1, "pads": 2, GL: 3, GR: 4, "grips": 5}
# 0x82 command: pads only
SIDE_CMD = {PL: 0, PR: 1, "pads": 2}
# 0x86 stream target / 0x44 actuator
TARGET = {GL: 0, GR: 1, "grips": 2, PL: 3, PR: 4, "pads": 5}
TARGET_INV = {v: k for k, v in TARGET.items()}
# 0x87 / 0x89 push selector ≠ 0x86 target (fw disassembly + 0x44 tests, Haptictest/issue_tp_right_push.md).
# stock: 4 = right GRIP, 1 = ignored, 5 = both pads, no right-pad-only value.
# patched fw (IBEX_FW_6A628345_tpright.fw, Steam Controller/optional/tpright-fix): push = 0x86 table.
PUSH_STOCK = {GL: 0, GR: 4, "grips": 2, PL: 3, PR: 5, "pads": 5}
PUSH_FIXED = dict(TARGET)

# stream formats: fmt = enc*4 + rate_idx
ENC_S16, ENC_S8, ENC_ULAW = 0, 1, 2
RATES = (8000, 4000, 2000, 1000)


def fmt(enc: int, rate: int) -> int:
    return enc * 4 + RATES.index(rate)


CMD_STOP, CMD_CLICK, CMD_STRONG = 0, 1, 2
GAIN_MIN, GAIN_MAX = -23, 24
TONE_SUSTAIN = 0x7FFF


def _g(db: float) -> int:
    return int(max(GAIN_MIN, min(GAIN_MAX, round(db))))


# --- report builders ---------------------------------------------------------
def rpt_pulse(side: str, on_us: int, off_us: int = 0, repeat: int = 1) -> bytes:
    return struct.pack("<BBHHH", 0x81, SIDE_PULSE[side], on_us, off_us, repeat)


def rpt_command(side: str, cmd: int, gain_db: float = 0) -> bytes:
    return struct.pack("<BBBb", 0x82, SIDE_CMD[side], cmd, _g(gain_db))


def rpt_tone(side: str, freq: int, dur_ms: int, gain_db: float = 0,
             lfo_hz: int = 0, lfo_depth: int = 0) -> bytes:
    return struct.pack("<BBbHHHB", 0x83, SIDE_TONE[side], _g(gain_db),
                       _pad_f(side, freq), int(dur_ms), int(lfo_hz), int(lfo_depth))


def rpt_tone_stop(side: str) -> bytes:
    # gain byte 0x80 = stop (PadForge docs)
    return struct.pack("<BBBHHHB", 0x83, SIDE_TONE[side], 0x80, 0, 0, 0, 0)


def rpt_sweep(side: str, dur_ms: int, f0: int, f1: int, gain_db: float = 0) -> bytes:
    return struct.pack("<BBbHHH", 0x84, SIDE_TONE[side], _g(gain_db), int(dur_ms),
                       _pad_f(side, f0), _pad_f(side, f1))


def rpt_script(side: str, script_id: int, gain_db: float = 0) -> bytes:
    return struct.pack("<BBBb", 0x85, SIDE_TONE[side], script_id, _g(gain_db))


def rpt_stream_cfg(target: str, on: bool, format_: int = 0) -> bytes:
    return bytes([0x86, 2 if on else 1, TARGET[target], format_ if on else 0])


def rpt_push_grips(left: bytes, right: bytes) -> bytes:
    """0x88: both grips, ≤31 bytes each (µ-law: 31 samples, s16: 15 samples)."""
    n = len(left)
    assert n == len(right) and n <= 31
    buf = bytearray(64)
    buf[0], buf[1] = 0x88, n
    buf[2:2 + n] = left
    buf[33:33 + n] = right
    return bytes(buf)


def rpt_push_partial(target: str, data: bytes, table: dict = PUSH_STOCK) -> bytes:
    """0x89: explicit length (≤61 bytes). Selector from PUSH_STOCK / PUSH_FIXED (sink.push_table)."""
    assert len(data) <= 61
    return bytes([0x89, len(data), table[target]]) + data


def rpt_push_full(target: str, data: bytes, table: dict = PUSH_STOCK) -> bytes:
    """0x87: ≤62 bytes."""
    assert len(data) <= 62
    return bytes([0x87, table[target]]) + data


# feature report: FIRMWARE_UPDATE_REBOOT (normal reboot, ~1.2 s off USB). Clears stream configs that
# survive a stop. NOT 0x90 (= updater). Source: Steam Controller/analysis/BOOTLOADER_AND_UPDATE.md
FEATURE_REBOOT = bytes([0x01, 0x95, 0x00]) + bytes(61)


def _hidiocsfeature(n: int) -> int:
    return (3 << 30) | (n << 16) | (ord("H") << 8) | 0x06


# input state reports (0x42 full, 0x45 BLE, 0x47 timestamp). Triggers int16 @ 0x06/0x08
# (SDL TritonMTUFull_t, verified in sc2-research HID_REPORT_FORMAT.md)
STATE_IDS = (0x42, 0x45, 0x47)

STATUS_BITS = ("overrun", "stopped", "need_data", "enough", "cfg_invalid", "cfg_ok", "cfg_busy")


def parse_status(rep: bytes) -> tuple[str, set[str]] | None:
    """0x44 [actuator, status]."""
    if len(rep) < 3 or rep[0] != 0x44:
        return None
    act = TARGET_INV.get(rep[1], f"#{rep[1]}")
    return act, {n for i, n in enumerate(STATUS_BITS) if rep[2] >> i & 1}


def stop_all_reports() -> list[bytes]:
    return [
        rpt_stream_cfg("grips", False), rpt_stream_cfg("pads", False),
        rpt_command("pads", CMD_STOP),
        rpt_tone_stop("grips"), rpt_tone_stop("pads"),
    ]


# --- device discovery --------------------------------------------------------
@dataclass
class HidInfo:
    path: str
    pid: int
    link: str
    has_out80: bool
    name: str = ""


def _uevent(node: str) -> dict:
    out = {}
    try:
        with open(f"/sys/class/hidraw/{node}/device/uevent") as f:
            for line in f:
                k, _, v = line.strip().partition("=")
                out[k] = v
    except OSError:
        pass
    return out


def _desc_has_report_id(node: str, rid: int) -> bool:
    try:
        with open(f"/sys/class/hidraw/{node}/device/report_descriptor", "rb") as f:
            d = f.read()
    except OSError:
        return False
    return bytes([0x85, rid]) in d  # Report ID item


def find_devices() -> list[HidInfo]:
    found = []
    for p in sorted(glob.glob("/dev/hidraw*"), key=lambda s: int(s[11:] or 0)):
        node = os.path.basename(p)
        ue = _uevent(node)
        hid_id = ue.get("HID_ID", "")  # bus:VVVVVVVV:PPPPPPPP
        parts = hid_id.split(":")
        if len(parts) != 3:
            continue
        vid, pid = int(parts[1], 16), int(parts[2], 16)
        if vid != VID or pid not in PIDS:
            continue
        found.append(HidInfo(p, pid, PIDS[pid], _desc_has_report_id(node, 0x80),
                             ue.get("HID_NAME", "")))
    # Prefer nodes that declare the haptic output reports.
    found.sort(key=lambda h: (not h.has_out80, h.path))
    return found


# --- sinks ---------------------------------------------------------------------
class Sink:
    link = "none"

    def write(self, rep: bytes) -> None: ...
    def close(self) -> None: ...


class HidrawSink(Sink):
    """Direct hidraw I/O. Reader thread collects 0x44 status."""

    def __init__(self, path: str, link: str, pad_to_64: bool = False):
        self.path, self.link, self.pad = path, link, pad_to_64
        self.fd = os.open(path, os.O_RDWR)
        self.lock = threading.Lock()
        self.status: dict[str, set[str]] = {}
        self.status_counts: dict[str, int] = {}
        self.errors = 0
        self.trigger = {"l": 0.0, "r": 0.0}  # 0..1, from state reports (untested)
        self._run = True
        self._rt = threading.Thread(target=self._reader, daemon=True)
        self._rt.start()
        self.pr_fixed = self.probe_pr_fix() if link == "usb" else False
        self.push_table = PUSH_FIXED if self.pr_fixed else PUSH_STOCK

    def probe_pr_fix(self) -> bool:
        """Patched fw? Configure right pad, push 40 silent s16 packets with selector 4.
        Patched: right pad (0x44 actuator 4) reports buffer bits within ~10 ms. Stock: they go
        to the right grip, right pad stays silent. Nothing vibrates either way.
        Logic from own Haptictest/sc2_play.py tp_right_selector()."""
        self.status_counts.clear()
        self.write(rpt_stream_cfg(PR, False))
        time.sleep(0.01)
        self.write(rpt_stream_cfg(PR, True, fmt(ENC_S16, 4000)))
        silent = bytes([0x89, 60, PUSH_FIXED[PR]]) + bytes(60)
        for _ in range(40):
            self.write(silent)
        time.sleep(0.06)
        self.write(rpt_stream_cfg(PR, False))
        time.sleep(0.05)
        return any(self.status_counts.get(f"{PR}:{b}", 0) for b in ("overrun", "need_data", "enough"))

    def reboot(self) -> None:
        """Feature report 0x01 0x95: normal reboot. Device node goes away; reopen after ~2 s."""
        import fcntl
        buf = bytearray(FEATURE_REBOOT)
        fcntl.ioctl(self.fd, _hidiocsfeature(len(buf)), buf)
    def write(self, rep: bytes) -> None:
        if self.pad and len(rep) < 64:
            rep = rep + bytes(64 - len(rep))
        try:
            with self.lock:
                os.write(self.fd, rep)
        except OSError:
            self.errors += 1

    def _reader(self) -> None:
        while self._run:
            try:
                rep = os.read(self.fd, 64)  # read whole report, never 1 byte
            except OSError:
                time.sleep(0.05)
                continue
            if rep and rep[0] in STATE_IDS and len(rep) >= 10:
                tl, tr = struct.unpack_from("<hh", rep, 6)
                self.trigger = {"l": max(0, tl) / 32767, "r": max(0, tr) / 32767}
                continue
            st = parse_status(rep)
            if st:
                act, bits = st
                self.status[act] = bits
                for b in bits:
                    k = f"{act}:{b}"
                    self.status_counts[k] = self.status_counts.get(k, 0) + 1

    def close(self) -> None:
        for r in stop_all_reports():
            self.write(r)
        self._run = False
        try:
            os.close(self.fd)
        except OSError:
            pass


class LogSink(Sink):
    """Dry run: no controller. Records reports; engine also writes a WAV."""

    link = "dry"

    def __init__(self):
        self.reports: list[tuple[float, bytes]] = []
        self.status: dict = {}
        self.status_counts: dict = {}
        self.errors = 0
        self.trigger = {"l": 0.0, "r": 0.0}
        self.pr_fixed = True  # dry: assume patched (per-pad PCM)
        self.push_table = PUSH_FIXED

    def write(self, rep: bytes) -> None:
        self.reports.append((time.perf_counter(), rep))


def open_sink(dev: str | None = None, dry: bool = False, pad64: bool = False) -> Sink:
    if dry:
        return LogSink()
    devs = find_devices()
    if dev:
        info = next((d for d in devs if d.path == dev), None)
        return HidrawSink(dev, info.link if info else "usb", pad64)
    if not devs:
        raise RuntimeError("no Steam Controller (28de:1302/1303/1304) hidraw node found")
    d = devs[0]
    return HidrawSink(d.path, d.link, pad64)

"""Hardware tests (CLI). Order = devices/steam-controller-2026/WORKSTATION_PLAN.md.

  toolbox run -c haptics python3 -m workstation.measure list
  ... measure map          # 0x83 tone on each side code → confirm mapping
  ... measure sweep        # 0x84 sweep per actuator
  ... measure grippcm      # 0x86 + 0x88 tone on grips (L then R)
  ... measure padpcm       # 0x86 + 0x89/0x87 on pads (untested path)
  ... measure layer        # grip PCM bed + periodic firmware clicks
  ... measure latency      # simultaneity: fw pulse L vs PCM click R, random offsets
  ... measure probe        # patched fw (right-pad push selector 4)?
  ... measure reboot       # [0x01 0x95]: clears stream configs that survive a stop
  ... measure stop
Results append to measure_log.jsonl. Prompts only with --ask (mapping is known: RESEARCH.md §7/§11).
"""
from __future__ import annotations

import argparse
import json
import random
import time

import numpy as np

from . import dsp, sc2026 as sc
from .sc2026 import GL, GR, PL, PR

LOG = "measure_log.jsonl"


def log(kind, **kw):
    kw.update(kind=kind, t=time.time())
    with open(LOG, "a") as f:
        f.write(json.dumps(kw) + "\n")


ASK = False  # --ask: prompt for what was felt. Default: play + print only, felt = null


def ask(q):
    if not ASK:
        print("▶", q.split("?")[0].split(":")[0])
        time.sleep(0.5)  # gap so items stay apart by feel
        return None
    try:
        return input(q + " ").strip()
    except EOFError:
        return ""


def tone_ulaw(freq, rate, seconds, amp=0.8):
    t = np.arange(int(rate * seconds)) / rate
    return dsp.ulaw_encode(amp * np.sin(2 * np.pi * freq * t))


def stream(sink, rep_fn, data: bytes, chunk: int, rate: int):
    period = chunk / rate
    nxt = time.perf_counter()
    for i in range(0, len(data), chunk):
        while time.perf_counter() < nxt:
            pass
        sink.write(rep_fn(data[i:i + chunk]))
        nxt += period


def cmd_list(_):
    for d in sc.find_devices():
        print(d)
    if not sc.find_devices():
        print("none. controller on? udev rule for 28de?")


def cmd_map(sink):
    names = ["TP_L", "TP_R", "TP_BOTH", "INT_L(grip)", "INT_R(grip)", "INT_BOTH"]
    rev = {v: k for k, v in sc.SIDE_TONE.items()}
    for code, name in enumerate(names):
        sink.write(bytes([0x83, code, 0]) + (170).to_bytes(2, "little") + (400).to_bytes(2, "little") + bytes(3))
        time.sleep(0.6)
        a = ask(f"side {code} (expected {name}): where? [pl/pr/gl/gr/both-pads/both-grips/none]")
        log("map", report="0x83", code=code, expected=rev[code], felt=a)


def cmd_sweep(sink):
    for a in (PL, PR, GL, GR):
        sink.write(sc.rpt_sweep(a, 1500, 40, 1000, 0))
        time.sleep(1.7)
        r = ask(f"{a}: strongest part? [low/mid/high] + note")
        log("sweep", act=a, felt=r)


def cmd_grippcm(sink):
    rate = 8000 if sink.link == "usb" else 4000
    sink.write(sc.rpt_stream_cfg("grips", True, sc.fmt(sc.ENC_ULAW, rate)))
    time.sleep(0.05)
    tone = tone_ulaw(165, rate, 1.0)
    sil = bytes([0xFF]) * len(tone)
    for name, l, r in (("left", tone, sil), ("right", sil, tone)):
        stream(sink, lambda _c, l=l, r=r, i=[0]: _push(l, r, i), l, 31, rate)
        a = ask(f"grip {name} tone felt on? [gl/gr/both/none]")
        log("grippcm", expected=name, felt=a, rate=rate)


def _push(l, r, i):
    k = i[0]
    i[0] += 31
    return sc.rpt_push_grips(l[k:k + 31], r[k:k + 31])


def cmd_padpcm(sink):
    rate = 4000 if sink.link == "usb" else 2000
    eff = rate * sc.PAD_CLOCK  # real pad clock (LDV): pace + synthesize at this rate
    for rep in ("0x89", "0x87"):
        for tgt in (PL, PR):
            sink.write(sc.rpt_stream_cfg(tgt, True, sc.fmt(sc.ENC_ULAW, rate)))
            time.sleep(0.05)
            data = tone_ulaw(200, eff, 1.0)
            tb = sink.push_table  # stock fw: PR → selector 5 (both pads, if PL was streamed since boot)
            fn = (lambda c, t=tgt: sc.rpt_push_partial(t, c, tb)) if rep == "0x89" else (lambda c, t=tgt: sc.rpt_push_full(t, c, tb))
            stream(sink, fn, data, 61 if rep == "0x89" else 62, eff)
            a = ask(f"{rep} → {tgt}: felt? [pl/pr/none/other]")
            log("padpcm", report=rep, target=tgt, felt=a, rate=rate,
                status={k: sorted(v) for k, v in sink.status.items()})
            sink.write(sc.rpt_stream_cfg(tgt, False))


def cmd_layer(sink):
    rate = 8000 if sink.link == "usb" else 4000
    sink.write(sc.rpt_stream_cfg("grips", True, sc.fmt(sc.ENC_ULAW, rate)))
    bed = tone_ulaw(60, rate, 3.0, 0.5)
    t_end = time.perf_counter() + 3
    i = [0]
    period, nxt, nclick = 31 / rate, time.perf_counter(), time.perf_counter()
    while time.perf_counter() < t_end and i[0] < len(bed):
        now = time.perf_counter()
        if now >= nclick:
            sink.write(sc.rpt_pulse(GL, 5000))
            sink.write(sc.rpt_command("pads", sc.CMD_CLICK, 0))
            nclick += 0.5
        if now >= nxt:
            sink.write(_push(bed, bed, i))
            nxt += period
    a = ask("bed + clicks both felt at the same time? [y/n] + note")
    log("layer", felt=a)


def cmd_latency(sink, trials=12):
    """Simultaneity judgments. offset > 0 → PCM sent earlier by offset ms."""
    rate = 8000 if sink.link == "usb" else 4000
    sink.write(sc.rpt_stream_cfg("grips", True, sc.fmt(sc.ENC_ULAW, rate)))
    click = tone_ulaw(165, rate, 0.012)
    sil = bytes([0xFF]) * 31
    for _ in range(trials):
        off = random.choice([0, 20, 40, 60, 80, 100, 120])
        # keep stream fed with silence, insert click on right grip, pulse on left later
        # prime ≥ 250 ms silence so the device buffer is in steady state (not startup)
        prime = int(0.25 * rate / 31) + 1
        frames = [sil] * 40
        clk = click + bytes([0xFF]) * (31 - len(click) % 31)
        seq = [sil] * prime + [clk[i:i + 31] for i in range(0, len(clk), 31)] + frames
        t_click = prime * 31 / rate
        nxt, t0, sent_pulse = time.perf_counter(), time.perf_counter(), False
        for chunk in seq:
            while time.perf_counter() < nxt:
                if not sent_pulse and time.perf_counter() - t0 >= t_click + off / 1000:
                    sink.write(sc.rpt_pulse(GL, 5000))
                    sent_pulse = True
            sink.write(sc.rpt_push_grips(sil, chunk))
            nxt += 31 / rate
        if not sent_pulse:
            sink.write(sc.rpt_pulse(GL, 5000))
        a = ask("which first? [l=left fw pulse / r=right PCM / s=same]")
        log("latency", pcm_lead_ms=off, answer=a, rate=rate)
    print("analysis: offset where answers flip from 'r' to 'l' ≈ PCM extra latency")


def cmd_probe(sink):
    print("right-pad push fix (patched fw):", sink.pr_fixed)
    log("probe", pr_fixed=sink.pr_fixed)


def cmd_reboot(sink):
    """Clears stream configs that survive a stop. Controller is off USB ~1.2 s."""
    sink.reboot()
    print("reboot sent; reconnect in ~2 s")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["list", "probe", "reboot", "map", "sweep", "grippcm", "padpcm", "layer", "latency", "stop"])
    ap.add_argument("--dev")
    ap.add_argument("--pad64", action="store_true")
    ap.add_argument("--ask", action="store_true", help="prompt for what was felt (default: play only)")
    a = ap.parse_args(argv)
    global ASK
    ASK = a.ask
    if a.cmd == "list":
        return cmd_list(a)
    sink = sc.open_sink(a.dev, pad64=a.pad64)
    print(f"using {sink.path} ({sink.link})")
    try:
        if a.cmd != "stop":
            globals()[f"cmd_{a.cmd}"](sink)
    finally:
        if a.cmd != "reboot":
            sink.close()  # always stop-all


if __name__ == "__main__":
    main()

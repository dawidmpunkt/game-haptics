#!/usr/bin/env python3
"""Live receiver for the WWHD event tap (WWHD_HAPTIC_UDP=127.0.0.1:47800): prints each event with its
class from event_table.tsv. Test tool and reference for the effects side. Own code.

Usage: haptic_listen.py [port] [--all] [--seconds N] [--out file.jsonl]
  default: only haptic yes/maybe events; --all shows everything
JSON fields: t (us), step, kind (0 sound start, 10 shock, 11 quake, 12 quake custom, 13 stop quake,
20 sound stop, 30 Link action), id, pitch, vol, pan, info, flag, pattern, flags, proc, prev, pos, rel (camera: x right, y up,
z ahead), link, caller.
"""
import argparse, csv, json, math, socket, time
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("port", nargs="?", type=int, default=47800)
ap.add_argument("--all", action="store_true")
ap.add_argument("--seconds", type=float, default=0)
ap.add_argument("--out")
a = ap.parse_args()

table = {}
with (Path(__file__).with_name("event_table.tsv")).open() as f:
    for r in csv.DictReader(f, delimiter="\t"):
        table[int(r["hex"], 16)] = r

procs = {}  # Link actions (link_procs.py)
lp = Path(__file__).with_name("link_proc.tsv")
if lp.exists():
    with lp.open() as f:
        procs = {int(r["id"]): r for r in csv.DictReader(f, delimiter="\t")}

KIND = {10: "SHOCK", 11: "QUAKE", 12: "QUAKE*", 13: "QUAKE_STOP", 20: "SE_STOP"}


def direction(rel):
    if not rel:
        return ""
    x, y, z = rel
    ang = math.degrees(math.atan2(x, z))  # 0 = ahead, +90 = right
    return f"{ang:+4.0f}deg {math.hypot(x, z):6.0f}"


s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
s.bind(("127.0.0.1", a.port))
s.settimeout(0.5)
out = open(a.out, "w") if a.out else None
end = time.time() + a.seconds if a.seconds else None
n = 0
while end is None or time.time() < end:
    try:
        data = s.recv(2048)
    except socket.timeout:
        continue
    ev = json.loads(data)
    n += 1
    if out:
        out.write(data.decode())
    if ev["kind"] == 0:
        r = table.get(ev["id"], {})
        if not a.all and r.get("haptic", "maybe") == "no":
            continue
        print(f'{ev["step"]:7} {r.get("class", "?"):18} {r.get("name", hex(ev["id"])):36} '
              f'vol {ev["vol"]:.2f} {direction(ev["rel"])}')
    elif ev["kind"] == 30:
        p, q = procs.get(ev["proc"], {}), procs.get(ev["prev"], {})
        print(f'{ev["step"]:7} {"LINK " + p.get("group", "?"):18} {p.get("name", hex(ev["proc"])):36} '
              f'(from {q.get("name", hex(ev["prev"]))})')
    else:
        print(f'{ev["step"]:7} {KIND.get(ev["kind"], ev["kind"]):18} '
              f'pattern {ev.get("pattern", "-")} flags {ev.get("flags", "-")} caller {ev["caller"]}')
print(f"{n} events received")

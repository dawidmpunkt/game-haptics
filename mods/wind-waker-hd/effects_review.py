#!/usr/bin/env python3
"""Effect review table: every workstation preset -> layers (firmware voice / synthesized), origin, WWHD usage.

Usage: effects_review.py  -> effects_review.tsv (one row per preset layer) next to this script.
Origin = the commit that added the preset file + the preset's own "desc". Usage = bridge_map.tsv keys and how
many decomp sound ids / Link actions they cover. Own code.
"""
import csv, json, subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
PRESETS = REPO / "workstation" / "presets"
OUT = HERE / "effects_review.tsv"


def origin(path):
    r = subprocess.run(["git", "-C", str(REPO), "log", "--diff-filter=A", "--follow", "--format=%h %ad %s",
                        "--date=short", "--", str(path.relative_to(REPO))], capture_output=True, text=True)
    return (r.stdout.strip().splitlines() or ["(uncommitted)"])[-1]


def main():
    import sys
    sys.path.insert(0, str(HERE))
    import bridge
    sounds, procs = bridge.load_tables()
    mapping = bridge.load_map()
    used = {}
    for key, row in mapping.items():
        kind, what = key.split(":", 1)
        if kind == "snd":
            n = sum(1 for c, _, _, nm in sounds.values()
                    if nm == what or (c == what and f"snd:{nm}" not in mapping))
            label = f"{key} ({n} sounds)"
        elif kind == "act":
            n = sum(1 for nm, g in procs.values() if nm == what or (g == what and f"act:{nm}" not in mapping))
            label = f"{key} ({n} actions)"
        else:
            label = key
        used.setdefault(row["preset"], []).append(f"{label} [{row['mode']}]")
    rows = []
    for f in sorted(PRESETS.glob("*.json")):
        p = json.loads(f.read_text())
        if p.get("review") is False:  # test / superseded presets (review 2026-11-18)
            continue
        org = origin(f)
        for i, L in enumerate(p["layers"]):
            if L.get("voice"):
                typ, sig = "firmware voice", f"voice {L['voice']}" + (f", at {L['at']}" if L.get("at") else "")
            else:
                typ, sig = "synthesized", f"{L.get('gen')} {json.dumps(L.get('p', {}), separators=(',', ':'))}"
            rows.append({
                "preset": f.stem, "description": p.get("desc", ""), "origin": org,
                "layer": i + 1, "type": typ, "signal": sig,
                "dur_s": "" if L.get("dur") is None else L["dur"], "gain_db": L.get("gain_db", ""),
                "envelope": json.dumps(L.get("env", {}), separators=(",", ":")) if L.get("env") else "",
                "used_by_wwhd": "; ".join(used.get(f.stem, [])) or "(not used)",
                "review": "",
            })
    with OUT.open("w", newline="") as fh:
        w = csv.DictWriter(fh, rows[0].keys(), delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"{len({r['preset'] for r in rows})} presets, {len(rows)} layers -> {OUT.name}")


if __name__ == "__main__":
    main()

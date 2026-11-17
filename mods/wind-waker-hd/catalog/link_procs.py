#!/usr/bin/env python3
"""Hook L: Link action ids (daPy_lk_c::commonProcInit(proc), kind 30 in the event tap) -> name + group.

Usage: link_procs.py <decomp wwhd_src> [catalog.sqlite]  -> table link_proc(id, name, group_), link_proc.tsv
Ids are collected from the decomp's `daPyProc_<NAME>_e = 0x..` enums (CC0); groups are own rules (first match).
Own code.
"""
import csv, re, sqlite3, sys
from pathlib import Path

SRC = Path(sys.argv[1])
DB = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).with_name("catalog.sqlite")
OUT = Path(__file__).with_name("link_proc.tsv")

ENUM = re.compile(r"daPyProc_([A-Z0-9_]+)_e\s*=\s*(0x[0-9A-Fa-f]+|\d+)")
# group rules (own), first match wins; order matters (LAND_DAMAGE = landing, FRONT_ROLL_CRASH = roll)
GROUPS = [
    ("ladder", r"LADDER"),
    ("boat", r"SHIP|BOAT|SAIL|CANNON"),
    ("rope", r"ROPE"),
    ("climb_hang", r"CLIMB|(^|_)HANG|WALL_CATCH|ROOF"),
    ("push_pull", r"PUSH|PULL"),
    ("carry", r"GRAB|THROW|(^|_)PUT"),
    ("guard", r"GUARD|DEFENSE"),
    ("roll", r"(^|_)ROLL"),
    ("land", r"LAND"),
    ("slide", r"SLIDE|SLIP|ICE"),
    ("jump_fall", r"JUMP|FALL"),
    ("glide", r"FAN|GLIDE|LEAF"),
    ("swim", r"SWIM|WATER|DIVE"),
    ("crawl_sneak", r"CRAWL|HIDE"),
    ("damage", r"DAMAGE|NOCK|ELEC|FREEZE|BURN|DEAD|DIE"),
    ("item_demo", r"DEMO|TACT|ITEM|TALK|BOTTLE|CALL|SCOPE|EQUIP|FOOD|NOT_USE|VOMIT|GET|OPEN|LOOK"),
    ("combat", r"CUT|ATTACK|SIDE_STEP|BOW|HOOK|BOOMERANG|BOMB|HAMMER|SWORD|WEAPON|SWING"),
    ("move", r"WAIT|MOVE|RUN|WALK|STOP|ATN|SUBJECT|CROUCH|FRONT|BACK|SIDE"),
]
GROUPS = [(g, re.compile(r)) for g, r in GROUPS]


def main():
    ids = {}
    for p in sorted(SRC.rglob("*.h")) + sorted(SRC.rglob("*.cpp")):
        for name, val in ENUM.findall(p.read_text(errors="replace")):
            v = int(val, 0)
            if ids.setdefault(name, v) != v:
                print(f"conflict: {name} {ids[name]:#x} vs {v:#x} ({p.name})")
    rows = sorted((v, n, next((g for g, rx in GROUPS if rx.search(n)), "other")) for n, v in ids.items())
    db = sqlite3.connect(DB)
    db.executescript("DROP TABLE IF EXISTS link_proc;"
                     "CREATE TABLE link_proc (id INTEGER, name TEXT, group_ TEXT);")
    db.executemany("INSERT INTO link_proc VALUES (?,?,?)", rows)
    db.commit()
    with OUT.open("w", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(["id", "hex", "name", "group"])
        w.writerows((v, f"{v:02X}", n, g) for v, n, g in rows)
    dup = len(rows) - len({v for v, _, _ in rows})
    print(f"{len(rows)} names, {len(rows) - dup} distinct ids ({dup} ids with several names)")


if __name__ == "__main__":
    main()

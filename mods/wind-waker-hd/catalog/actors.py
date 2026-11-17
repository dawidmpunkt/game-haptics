#!/usr/bin/env python3
"""E2: actor names from the decomp file headers ("Boss - Molgera", "Enemy - Bokoblin", ...).

Usage: actors.py <decomp wwhd_src> [catalog.sqlite]  -> table actor(file, name, kind, descr)
kind: boss / miniboss / enemy / npc / object / player / other (header category, else keywords).
Own code; names from the CC0 decomp.
"""
import re, sqlite3, sys
from pathlib import Path

SRC = Path(sys.argv[1]) / "d" / "actor"
DB = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).with_name("catalog.sqlite")

CAT = re.compile(r"\b(Mini-Boss|Boss|Enemy|NPC|Npc|Object|Obj)\s*-\s*([^:(/*\n]+)")
KINDS = {"mini-boss": "miniboss", "boss": "boss", "enemy": "enemy", "npc": "npc", "object": "object", "obj": "object"}
# fallback keywords (own list) for headers without a category
KEYWORDS = [("player", r"\bLink\b|player"), ("boss", r"Ganon|Ganondorf"), ("npc", r"\bNPC\b|merchant|villager"),
            ("object", r"door|switch|lift|statue|pot|chest|bridge|platform|gate|block|rock|tree|lava|object")]


def header(path):
    lines = []
    for ln in path.read_text(errors="replace").split("\n")[:8]:
        s = re.sub(r"^\s*(/\*+|\*+/?|//)\s*", "", ln).strip()
        s = re.sub(r"\*/\s*$", "", s).strip()
        if not s or re.fullmatch(r"d_a_\w+\.cpp( \(WWHD\))?", s):
            continue
        lines.append(s)
    return " ".join(lines)[:300]


def main():
    db = sqlite3.connect(DB)
    db.executescript("DROP TABLE IF EXISTS actor;"
                     "CREATE TABLE actor (file TEXT PRIMARY KEY, name TEXT, kind TEXT, descr TEXT);")
    rows = []
    for p in sorted(SRC.glob("d_a_*.cpp")):
        h = header(p)
        m = CAT.search(h)
        if m:
            kind, name = KINDS[m.group(1).lower()], m.group(2).strip().rstrip(".,;")
        else:
            name = re.split(r"[.:;]\s", h, maxsplit=1)[0][:80] if h else p.stem
            kind = next((k for k, rx in KEYWORDS if re.search(rx, h, re.I)), "other")
        if p.stem.startswith("d_a_player"):
            kind, name = "player", "Link"
        name = re.split(r"\s+(?:Ported|The GameCube|GameCube|reconstructed|verified|in the style|private)\b|[,(]", name)[0].strip()
        rows.append((p.name, name, kind, h))
    db.executemany("INSERT INTO actor VALUES (?,?,?,?)", rows)
    db.commit()
    print(f"{len(rows)} actor files")


if __name__ == "__main__":
    main()

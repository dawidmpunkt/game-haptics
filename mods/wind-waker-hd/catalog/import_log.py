#!/usr/bin/env python3
"""S2: import a WWHD_HAPTIC_LOG TSV into catalog.sqlite (table event, view v_se).

Usage: import_log.py <log.tsv> <run label> [catalog.sqlite]
Re-importing the same label replaces that run. Own code.
kind 0 = JAIZelBasic::seStart core (r4 = id, r5 = pos*, f1..f4 = pitch, volume, pan, dolby per decomp);
kind 1..6 = mDoAud_* wrappers (raw registers, layout differs per wrapper).
"""
import csv, sqlite3, sys
from pathlib import Path

LOG, RUN = Path(sys.argv[1]), sys.argv[2]
DB = Path(sys.argv[3]) if len(sys.argv) > 3 else Path(__file__).with_name("catalog.sqlite")

DDL = """
CREATE TABLE IF NOT EXISTS event (
  run TEXT, t_us INTEGER, step INTEGER, kind INTEGER,
  r3 INTEGER, r4 INTEGER, r5 INTEGER, r6 INTEGER, r7 INTEGER, r8 INTEGER,
  f1 REAL, f2 REAL, f3 REAL, f4 REAL,
  px REAL, py REAL, pz REAL, lx REAL, ly REAL, lz REAL, lr INTEGER
);
DROP VIEW IF EXISTS v_se;
CREATE VIEW v_se AS
  SELECT e.run, e.t_us, e.step, e.r4 AS id, s.name, s.prefix_group,
         e.r6 AS info, e.r7 AS reverb, e.r8 AS flag,
         e.f1 AS pitch, e.f2 AS volume, e.f3 AS pan, e.f4 AS dolby,
         e.px, e.py, e.pz, e.lx, e.ly, e.lz,
         CASE WHEN e.px IS NULL OR e.lx IS NULL THEN NULL ELSE
           sqrt((e.px-e.lx)*(e.px-e.lx)+(e.py-e.ly)*(e.py-e.ly)+(e.pz-e.lz)*(e.pz-e.lz)) END AS dist,
         printf('%08X', e.lr) AS caller
  FROM event e LEFT JOIN se s ON s.id = e.r4
  WHERE e.kind = 0;
"""


def val(x, hexa=False):
    if x == "-" or x == "":
        return None
    return int(x, 16) if hexa else float(x)


def main():
    db = sqlite3.connect(DB)
    db.executescript(DDL)
    db.execute("DELETE FROM event WHERE run = ?", (RUN,))
    rows = []
    with LOG.open() as f:
        for r in csv.DictReader(f, delimiter="\t"):
            if r.get("lr") is None:
                continue  # last line cut off (game killed mid-write)
            rows.append((RUN, int(r["t_us"]), int(r["step"]), int(r["kind"]),
                         *(val(r[k], True) for k in ("r3", "r4", "r5", "r6", "r7", "r8")),
                         *(val(r[k]) for k in ("f1", "f2", "f3", "f4", "px", "py", "pz", "lx", "ly", "lz")),
                         val(r["lr"], True)))
    db.executemany("INSERT INTO event VALUES (" + ",".join("?" * 21) + ")", rows)
    db.commit()
    print(f"{RUN}: {len(rows)} events")


if __name__ == "__main__":
    main()

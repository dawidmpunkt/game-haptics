#!/usr/bin/env python3
"""S2: import a WWHD_HAPTIC_LOG TSV into catalog.sqlite (table event, view v_se).

Usage: import_log.py <log.tsv> <run label> [catalog.sqlite]
Re-importing the same label replaces that run. Own code.
kind 0 = JAIZelBasic::seStart core (r4 = id, r5 = pos*, f1..f4 = pitch, volume, pan, dolby per decomp);
kind 1..6 = mDoAud_* wrappers (raw registers, layout differs per wrapper);
kind 30 = Link action change (r4 = new proc, r5 = previous proc; view v_link_action needs link_procs.py first).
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
  px REAL, py REAL, pz REAL, lx REAL, ly REAL, lz REAL, lr INTEGER,
  rx REAL, ry REAL, rz REAL  -- relative to the camera: right, up, ahead
);
DROP VIEW IF EXISTS v_se;
CREATE VIEW v_se AS
  SELECT e.run, e.t_us, e.step, e.r4 AS id, s.name, s.prefix_group,
         e.r6 AS info, e.r7 AS reverb, e.r8 AS flag,
         e.f1 AS pitch, e.f2 AS volume, e.f3 AS pan, e.f4 AS dolby,
         e.px, e.py, e.pz, e.lx, e.ly, e.lz, e.rx, e.ry, e.rz,
         CASE WHEN e.px IS NULL OR e.lx IS NULL THEN NULL ELSE
           sqrt((e.px-e.lx)*(e.px-e.lx)+(e.py-e.ly)*(e.py-e.ly)+(e.pz-e.lz)*(e.pz-e.lz)) END AS dist,
         printf('%08X', e.lr) AS caller
  FROM event e LEFT JOIN se s ON s.id = e.r4
  WHERE e.kind = 0;
DROP VIEW IF EXISTS v_vib;
CREATE VIEW v_vib AS
  SELECT e.run, e.t_us, e.step,
         CASE e.kind WHEN 10 THEN 'shock' WHEN 11 THEN 'quake' WHEN 12 THEN 'quake_custom'
                     WHEN 13 THEN 'stop_quake' END AS call,
         CASE WHEN e.kind IN (10, 11) THEN e.r4 END AS pattern,
         CASE e.kind WHEN 10 THEN e.r5 WHEN 11 THEN e.r5 WHEN 12 THEN e.r6 WHEN 13 THEN e.r4 END AS flags,
         m.length AS motor_len, m.mask AS motor_mask,
         e.px AS dx, e.py AS dy, e.pz AS dz,  -- camera-shake direction, not a position
         e.lx, e.ly, e.lz, printf('%08X', e.lr) AS caller
  FROM event e
  LEFT JOIN vib_pattern m ON m.idx = e.r4
       AND m.tbl = CASE e.kind WHEN 10 THEN 'MS' WHEN 11 THEN 'MQ' END
  WHERE e.kind BETWEEN 10 AND 13;
DROP VIEW IF EXISTS v_se_stop;
CREATE VIEW v_se_stop AS
  SELECT run, t_us, step, px, py, pz, lx, ly, lz, printf('%08X', lr) AS caller
  FROM event WHERE kind = 20;
DROP VIEW IF EXISTS v_link_action;
CREATE VIEW v_link_action AS  -- kind 30: Link action change (link_procs.py fills link_proc)
  SELECT e.run, e.t_us, e.step, e.r4 AS proc, n.name, n.group_, e.r5 AS prev, p.name AS prev_name,
         (LEAD(e.t_us) OVER (PARTITION BY e.run ORDER BY e.t_us) - e.t_us) / 1000 AS dur_ms,
         e.px, e.py, e.pz
  FROM event e LEFT JOIN link_proc n ON n.id = e.r4 LEFT JOIN link_proc p ON p.id = e.r5
  WHERE e.kind = 30;
"""


def val(x, hexa=False):
    if x == "-" or x == "":
        return None
    return int(x, 16) if hexa else float(x)


def main():
    db = sqlite3.connect(DB)
    db.executescript(DDL)
    if "rx" not in [c[1] for c in db.execute("PRAGMA table_info(event)")]:
        db.execute("DROP TABLE event"); db.executescript(DDL)  # old layout (before rx..rz)
    db.execute("DELETE FROM event WHERE run = ?", (RUN,))
    rows = []
    with LOG.open() as f:
        for r in csv.DictReader(f, delimiter="\t"):
            if r.get("lr") is None:
                continue  # last line cut off (game killed mid-write)
            rows.append((RUN, int(r["t_us"]), int(r["step"]), int(r["kind"]),
                         *(val(r[k], True) for k in ("r3", "r4", "r5", "r6", "r7", "r8")),
                         *(val(r[k]) for k in ("f1", "f2", "f3", "f4", "px", "py", "pz", "lx", "ly", "lz")),
                         val(r["lr"], True),
                         *(val(r.get(k, "-")) for k in ("rx", "ry", "rz"))))
    db.executemany("INSERT INTO event VALUES (" + ",".join("?" * 24) + ")", rows)
    db.commit()
    print(f"{RUN}: {len(rows)} events")


if __name__ == "__main__":
    main()

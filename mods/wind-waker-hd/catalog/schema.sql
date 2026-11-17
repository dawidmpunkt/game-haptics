-- WWHD static event catalog (S1). Rebuilt by build_catalog.py.
CREATE TABLE se (
  id INTEGER PRIMARY KEY,      -- JA_SE_* value
  name TEXT NOT NULL,          -- first name seen for this id
  aliases TEXT,                -- other names with same id, comma-separated
  prefix_group TEXT,           -- e.g. ATM, LK, OBJ (from name)
  header TEXT
);
CREATE TABLE se_callsite (
  file TEXT, line INTEGER, func TEXT,
  variant TEXT,                -- mDoAud_seStart, seStartLevel, ...
  id_expr TEXT,                -- first argument as written
  id_resolved INTEGER,         -- NULL if not a literal / known name
  actor_file TEXT              -- d_a_*.cpp basename, else NULL
);
CREATE TABLE vib_callsite (
  file TEXT, line INTEGER, func TEXT,
  call TEXT,                   -- StartShock / StartQuake / StartQuakeCustom
  pattern TEXT, flags TEXT, coord_expr TEXT,
  pattern_resolved INTEGER, flags_resolved INTEGER,
  actor_file TEXT
);
CREATE TABLE vib_pattern (
  tbl TEXT, idx INTEGER,       -- CS/MS = shock, CQ/MQ = quake; C* camera, M* motor
  rounds INTEGER, length INTEGER, mask TEXT,
  PRIMARY KEY (tbl, idx)
);

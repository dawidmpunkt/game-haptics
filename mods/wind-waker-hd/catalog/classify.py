#!/usr/bin/env python3
"""S3: event table. Every SE id -> event class + haptic suggestion (yes/maybe/no) + spatial flag.

Usage: classify.py [catalog.sqlite]   -> table se_class, view v_event_table, file event_table.tsv
Rule-based on the SE name tokens (first match wins), call-site actor/function shown as context
for review. Own rules; names from the CC0 decomp.
"""
import re, sqlite3, sys
from pathlib import Path

HERE = Path(__file__).parent
DB = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "catalog.sqlite"

# (class, haptic, regex on "PREFIX_REST" name without JA_SE_), first match wins.
# haptic: yes = clear physical event; maybe = depends on taste/intensity; no = UI, speech, music.
RULES = [
    # never haptic
    ("voice",            "no",    r"^CV_|^LK_V_|^LK_W?V_|VOICE|^TALK|^LETTER|^READ"),
    ("ui_system",        "no",    r"WTAKT_SWING|^SYS|^ITM|^ITEM|^ME_|^MINIGAME|^15PUZZLE|^TITLE|^CAMERA|^SUBJ|^TIMER|^CANCEL|^QUIT|^START|^END|^INDICATOR|^CTRL|^OP|^SPOILS|^AUC|^ALMOST|^PLAYSPOT|^TELESCOPE|^LUPY|_GET|^HEART|^MP_|^CONSUMP|^PRE_|^FORCE|^RED|^BLUE|CURSOR|SELECT|MENU|^VS|^DEMO"),
    ("music_song",       "no",    r"^W?TAKT|^MAGIC|SONG|MELODY|^CHUYA"),
    ("ground_rumble",    "yes",   r"JINARI|QUAKE|JISHIN|RUMBLE"),
    # Link combat
    ("parry_guard",      "yes",   r"GUARD|SHIELD|SHELD|_TATE|PARRY|HAJIKI|REPEL|JUST"),
    ("hit_taken",        "yes",   r"^LK_.*(DAMAGE|DMG|FREEZE)|^LK_.*(ELEC|BIRI|BURN|FIRE_DAM)|SHOCK"),
    ("weapon_hit",       "yes",   r"WEP_HIT|SW_HIT|_HIT(_|$)|HIT_|SLASH_HIT|STAB|^OBJ_COL_|^LK_BODYATTACK"),
    ("sword_swing",      "yes",   r"^LK_(?!ROPE|FAN|WTAKT).*(SW_|SWORD|SWING|KAZEKIRI|KAITEN|CUT)|^LK_JUMP_ATTACK"),
    ("bow_arrow",        "yes",   r"ARROW|BOW"),
    ("hookshot_grapple", "yes",   r"^(?!CM_)(LK_HS|.*HOOK|.*ROPE|.*GRAPPLE)"),
    ("tool_use",         "maybe", r"^LK_.*(BKM|BOOM|HAMMER|BOMB_SET|LANCE|DEKU|LEAF|FAN|ESA)"),
    # Link body
    ("land_fall",        "yes",   r"^LK_.*(LANDING|LAND|FALL|JUMP_END|ROLL|BOUND)"),
    ("jump",             "maybe", r"^LK_.*JUMP"),
    ("footstep",         "maybe", r"^LK_.*(FOOT|STEP|WALK|RUN|SLIP|SUS)|^FT_"),
    ("climb_hang",       "maybe", r"^LK_.*(CLIMB|HANG|LADDER|CRAWL|HOFUKU|PUSH|PULL|LIFT)|^FT_.*(LADDER|SUSBRIDGE)"),
    ("swim_water",       "maybe", r"^LK_.*(SWIM|WATER|DIVE|SPLASH)"),
    # enemies / bosses
    ("enemy_attack",     "yes",   r"^CM_.*(ATTACK|ATK|ATKVINE|BITE|PUNCH|SLAM|CLAP|BEAM|FIRE|SHOT|THROW|SWING|GRAB|PECK|NAIL|SPIT|SUMMON|HIFUKI|KAZEKIRI)"),
    ("enemy_heavy_step", "yes",   r"^CM_.*(FOOT|STEP|STOMP|WALK|LANDING|LAND|FALL|BOUND|JUMP|SAND|DIG|CRASH_WALL|ENTER_GND|DIVE|RISE)"),
    ("enemy_damage_die", "maybe", r"^CM_.*(DAMAGE|DIE|DEAD|DOWN|DEATH|BRK|BREAK)"),
    # world
    ("explosion",        "yes",   r"BOMB|EXPLODE|BLAST|CANNON_FIRE|BAKU|FIREBLAST|VOLCANO|MAGMA"),
    ("break_crash",      "yes",   r"BRK|BREAK|CRASH|COLLAPSE|SMASH|SHATTER"),
    ("door_gate",        "yes",   r"^(?!CM_).*(DOOR|GATE|SHUTTER|SHTR|STR_OP|_OPEN|_CLOSE|TOBIRA|TBOX|UNLOCK)|^OPEN|^CLOSE"),
    ("mechanism",        "maybe", r"^(?!CM_).*(LIFT|CRANE|SWITCH|MECHA|GEAR|ELEVATOR|STATUE|PUSH|BLOCK|MOVE|ROLL|ROTATE|WARP|WAPR)"),
    ("impact_object",    "maybe", r"BOUND|LANDING|DROP|THUD|ROCK|POT|BARREL|TREE"),
    ("object_impact",    "maybe", r"^OBJ_.*(FALL|LAND|SPRING|PUT_STONE)"),
    ("object_switch",    "maybe", r"^OBJ_.*(_SW_|SW_ON|SW_OFF|TOGE|STAIR|BRIDGE_O)"),
    ("rain_weather",     "yes",   r"(^|_)(RAIN|THUNDER|KAMINARI|LIGHTNING|STORM|HAIL)"),
    ("wind",             "maybe", r"WIND|KAZE|TORNADO|CYCLONE"),
    ("boat",             "yes",   r"^SHIP|BOAT|SAIL|RUDDER|CRUISE"),
    ("water_sea",        "maybe", r"WATER|SEA|WAVE|SPLASH|WATERFALL|SEASHORE|SWIM|GEYSER|W_UP|W_OUT"),
    ("fire",             "maybe", r"FIRE|TORCH|FLAME|BURN|IGNITION"),
    ("ambient",          "no",    r"^ATM|^ISLE"),
    ("enemy_other",      "no",    r"^CM_"),
    ("object_other",     "no",    r"^OBJ"),
]
RULES = [(c, h, re.compile(r)) for c, h, r in RULES]

# own idea: Link, his boat and the UI are body-centred (spatial=0); everything else is in the world
BODY_PREFIX = {"LK", "SHIP", "FT", "SYS", "ITM", "ITEM", "TAKT", "WTAKT", "MINIGAME", "LETTER", "TALK", "TITLE",
               "15PUZZLE", "ME", "CAMERA", "SUBJ", "TIMER", "BS"}


def main():
    db = sqlite3.connect(DB)
    db.executescript("""
DROP TABLE IF EXISTS se_class;
CREATE TABLE se_class (id INTEGER PRIMARY KEY, class TEXT, haptic TEXT, spatial INTEGER, rule TEXT);
DROP VIEW IF EXISTS v_event_table;
CREATE VIEW v_event_table AS
  SELECT s.id, printf('%04X', s.id) AS hex, s.name, s.prefix_group AS grp, c.class, c.haptic, c.spatial,
         (SELECT group_concat(DISTINCT replace(cs.file, 'd/actor/', '') || ':' || cs.func)
            FROM se_callsite cs WHERE cs.id_resolved = s.id) AS context
  FROM se s JOIN se_class c ON c.id = s.id;
""")
    rows = []
    for sid, name in db.execute("SELECT id, name FROM se"):
        n = name[len("JA_SE_"):]
        for cls, hap, rx in RULES:
            if rx.search(n):
                rows.append((sid, cls, hap, 0 if n.split("_")[0] in BODY_PREFIX or n.startswith("OBJ_BS_BOAT") else 1, rx.pattern))
                break
        else:
            rows.append((sid, "unclassified", "maybe", 1, None))
    db.executemany("INSERT INTO se_class VALUES (?,?,?,?,?)", rows)
    db.commit()
    out = HERE / "event_table.tsv"
    cur = db.execute("SELECT hex, name, grp, class, haptic, spatial, ifnull(context,'') FROM v_event_table "
                     "ORDER BY haptic='no', class, name")
    with out.open("w") as f:
        f.write("hex\tname\tgroup\tclass\thaptic\tspatial\tcontext\n")
        for r in cur:
            f.write("\t".join(str(x) for x in r) + "\n")
    print(f"{len(rows)} ids -> {out.name}")


if __name__ == "__main__":
    main()

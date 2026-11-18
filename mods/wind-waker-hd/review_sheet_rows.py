"""review_sheet_rows.py [out.json] (own code, 2026-11-18). Rows for the review sheet: per effect a whole-effect row + its layer rows, review/notes from the GUI notes file,
'should convey' from VIBRATION_SOURCES.md §4 (+ new presets, marked [round 2/3])."""
import csv, json, sys
from pathlib import Path
H = Path(__file__).resolve().parent
SC = {
    "step_grass": "step, soft ground", "step_gravel": "step, loose surface", "step_metal": "hard contact, ringing material",
    "sword_swing": "swing timing only", "parry_perfect": "hard block, timing", "hit_left": "being hit, side",
    "explosion": "blast, size, distance", "thunder": "storm, distance", "ground_rumble": "quake, big thing moving",
    "rain_light": "drops, intensity", "rain_heavy": "drops, intensity", "boat": "sailing, sea state, speed",
    "swim": "strokes", "wind_sweep": "gust, direction", "machinery": "mechanism working", "climb_hang": "grab",
    "bow_release": "string snap", "charge_weapon": "build-up", "projectile_r_to_l": "chain out -> hit",
    "electric_shock": "being shocked", "ambience_room": "place (sea, fire)",
    "thunder_bolt": "near lightning strike: bolt, then rumble [round 2]",
    "thunder_ambient": "storm bed, distant bolts [round 2]",
    "sword_slash_metal": "swing + metal ring (optional variant) [round 2]",
    "sword_swing_tone_soft": "comparison variant of sword_swing [round 2]",
    "wind_sweep_noise": "comparison variant of wind_sweep [round 2]",
    "engine_idle_to_rev": "engine RPM (not used by WWHD)", "latency_pcm_click": "test: PCM latency",
}
rows = list(csv.DictReader(open(H / "effects_review.tsv"), delimiter="\t"))
notes = {(r["preset"], r["layer"]): r for r in csv.DictReader(open(H / "effects_review_notes.tsv"), delimiter="\t")}


def txt(v):
    if v is None or v == "":
        return None
    v = str(v)
    return "'" + v if v[0] in "=+-@" or v[0].isdigit() else v


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


out, seen = [], []
for r in rows:
    p = r["preset"]
    if p not in seen:
        seen.append(p)
        n = notes.get((p, ""), {})
        nl = sum(1 for x in rows if x["preset"] == p)
        out.append([p, None, "effect (whole)", f"{nl} layer(s)", n.get("review") or "To review", txt(n.get("notes")),
                    SC.get(p), txt(r["used_by_wwhd"]), txt(r["description"]), txt(r["origin"]), None, None, None])
    n = notes.get((p, r["layer"]), {})
    out.append([p, int(r["layer"]), r["type"], txt(r["signal"]), n.get("review") or "To review", txt(n.get("notes")),
                None, None, None, None, num(r["dur_s"]), num(r["gain_db"]), txt(r["envelope"])])
print(len(out), "rows", len(json.dumps(out)), "bytes")
Path(sys.argv[1] if len(sys.argv) > 1 else "sheet_rows.json").write_text(json.dumps(out, ensure_ascii=False))

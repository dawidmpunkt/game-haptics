"""bridge.py: synthetic events built from the static decomp tables (no game, no controller).
Run: toolbox run -c haptics python3 -m pytest -q mods/wind-waker-hd/test_bridge.py  (from the repo root)"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bridge  # noqa: E402

SOUNDS, PROCS = bridge.load_tables()
MAP = bridge.load_map()


def router():
    return bridge.Router(SOUNDS, PROCS, MAP)


def sound_id(cls, world=None):
    return next(i for i, (c, _, w, n) in SOUNDS.items()  # skip sounds with their own row
                if c == cls and (world is None or w == world) and f"snd:{n}" not in MAP)


def proc_id(key):
    what = key.split(":", 1)[1]
    return next(i for i, (n, g) in PROCS.items() if n == what or (g == what and f"act:{n}" not in MAP))


def by_name(name):
    return next((i for i, (_, _, _, n) in SOUNDS.items() if n == name), None)


def snd(i, step=100, rel=None):
    return {"kind": 0, "id": i, "step": step, "rel": rel}


def test_every_map_key_exists_in_the_decomp_tables():
    for key in MAP:
        kind, what = key.split(":", 1)
        what = what.split("@")[0]  # snd:<NAME>@<ground type>
        if kind == "snd":
            assert any(what in (c, n) for c, _, _, n in SOUNDS.values()), key
        elif kind == "act":
            assert any(what in (n, g) for n, g in PROCS.values()), key
        elif kind == "hit":
            assert key in bridge.HIT_KEYS, key
        else:
            assert key in bridge.VIB_KEY.values(), key


def test_each_mapped_event_plays_its_preset():
    for key, row in MAP.items():
        if row["preset"] == "-":
            continue
        r = router()
        kind, _ = key.split(":", 1)
        if kind == "snd":
            name, _, surf = key[4:].partition("@")
            ev = snd(by_name(name) or sound_id(name), rel=[0.0, 0.0, 500.0])
            if surf:
                ev = dict(ev, kind=7, info=int(surf))
        elif kind == "act":
            ev = {"kind": 30, "proc": proc_id(key), "prev": 4, "step": 100}
        elif kind == "hit":
            ev = {"kind": 8, "step": 100, "damage": 1, "dead": int(key == "hit:link_kill"),
                  "by_link": int(key.startswith("hit:link")), "on_link": int(key == "hit:on_link"),
                  "rel": [0.0, 0.0, 300.0]}
        else:
            ev = {"kind": {v: k for k, v in bridge.VIB_KEY.items()}[key], "step": 100}
        if row["preset"] in bridge.ONBOARD:  # boat sounds need Link on his boat first
            r.route({"kind": 30, "proc": proc_id("act:SHIP_STEER"), "prev": 4, "step": 99}, -1.0)
        acts = r.route(ev, 0.0)
        assert [(a[0], a[2]["preset"]) for a in acts if a[0] == "play"] == [("play", row["preset"])], key


def test_ladder_rungs_each_play():
    r = router()
    rung = next(i for i, (n, _) in PROCS.items() if n == "LADDER_MOVE")
    plays = [r.route({"kind": 30, "proc": rung, "prev": rung, "step": 4044 + 9 * k}, 0.55 * k) for k in range(5)]
    assert all(p and p[0][2]["preset"] == "step_metal" for p in plays)


def test_unmapped_and_voice_do_nothing():
    r = router()
    assert r.route(snd(sound_id("voice")), 0.0) == []
    wait = next(i for i, (n, _) in PROCS.items() if n == "WAIT")
    assert r.route({"kind": 30, "proc": wait, "prev": 0, "step": 1}, 0.0) == []


def test_loop_resend_plays_once_and_hold_releases_after_gap():
    r = router()
    rain = sound_id("rain_weather")
    acts = [r.route(snd(rain, step=s, rel=[0.0, 0.0, 0.0]), s / 30) for s in range(100, 110)]
    assert sum(len(a) for a in acts) == 1 and acts[0][0][3] == (0.0, 1.0)  # centred; y unused for directional sources (apply)
    assert r.tick(110 / 30 + 0.1) == []
    assert r.tick(110 / 30 + 0.5) == [("release", f"snd:rain_weather#{rain:X}")]


def test_once_releases_after_hold_s():
    r = router()
    land = next(i for i, (n, _) in PROCS.items() if n == "LAND")
    (_, tag, row, _, _), = r.route({"kind": 30, "proc": land, "prev": 4, "step": 1}, 1.0)
    assert r.tick(1.0 + row["hold_s"] / 2) == []
    assert r.tick(1.0 + row["hold_s"] + 0.01) == [("release", tag)]


def test_action_and_sound_of_one_landing_play_once():
    r = router()
    land = next(i for i, (n, _) in PROCS.items() if n == "LAND")
    a = r.route({"kind": 30, "proc": land, "prev": 4, "step": 1}, 1.0)
    b = r.route(snd(sound_id("land_fall"), step=1), 1.01)
    assert len(a) == 1 and b == []


def test_direction_and_distance():
    r = router()
    step = sound_id("enemy_heavy_step", world=True)
    right = r.route(snd(step, step=1, rel=[300.0, 0.0, 0.0]), 1.0)[0][3]
    left = r.route(snd(step, step=10, rel=[-300.0, 0.0, 0.0]), 2.0)[0][3]
    ahead = r.route(snd(step, step=20, rel=[0.0, 0.0, 300.0]), 3.0)[0][3]
    assert right[0] == 1.0 and left[0] == -1.0 and ahead[0] == 0.0
    assert r.route(snd(step, step=30, rel=[0.0, 0.0, 9999.0]), 4.0) == []  # too far


def test_body_events_are_centred():
    r = router()
    dmg = next(i for i, (n, _) in PROCS.items() if n == "DAMAGE")
    (_, _, row, pos, _), = r.route({"kind": 30, "proc": dmg, "prev": 4, "step": 1}, 1.0)
    assert row["preset"] == "hit_left" and pos == (None, None)  # no balance, plays as designed (strong left)


def test_single_sound_overrides_its_class():
    r = router()
    (_, _, row, _, _), = r.route(snd(by_name("JA_SE_ATM_RAIN_HARD"), rel=[0.0, 0.0, 0.0]), 1.0)
    assert row["preset"] == "rain_heavy"


def test_held_action_ends_with_next_action():
    r = router()
    charge, cut = (next(i for i, (n, _) in PROCS.items() if n == x) for x in ("CUT_TURN_CHARGE", "CUT_TURN"))
    assert r.route({"kind": 30, "proc": charge, "prev": 4, "step": 1}, 1.0)[0][2]["preset"] == "charge_weapon"
    acts = r.route({"kind": 30, "proc": cut, "prev": charge, "step": 40}, 2.0)
    assert acts[0] == ("release", "act:CUT_TURN_CHARGE") and acts[1][2]["preset"] == "sword_swing"


def test_no_effect_rows_and_distance_gain():
    r = router()
    hook = next(i for i, (n, _) in PROCS.items() if n == "HOOKSHOT_SUBJECT")
    assert r.route({"kind": 30, "proc": hook, "prev": 4, "step": 1}, 1.0) == []
    step = sound_id("enemy_heavy_step", world=True)
    near = r.route(snd(step, step=1, rel=[0.0, 0.0, 300.0]), 1.0)[0][4]
    far = r.route(snd(step, step=10, rel=[0.0, 0.0, 2000.0]), 2.0)[0][4]
    assert near == 1.0 and abs(far - 0.25) < 1e-9


def test_quake_holds_until_stop_quake():
    r = router()
    assert r.route({"kind": 11, "pattern": 3, "flags": 0, "step": 1}, 1.0)[0][1] == "vib:quake"
    assert r.tick(9.0) == []  # no gap release for quakes
    assert r.route({"kind": 13, "flags": 0, "step": 2}, 9.0) == [("release", "vib:quake")]


def test_apply_with_dry_engine():
    sink, eng, presets = bridge.open_engine(dry=True)
    try:
        assert {r["preset"] for r in MAP.values()} - {"-"} <= presets.keys()
        r, live = router(), {}
        land = next(i for i, (n, _) in PROCS.items() if n == "LAND")
        step = sound_id("enemy_heavy_step", world=True)
        n = bridge.apply(r.route({"kind": 30, "proc": land, "prev": 4, "step": 1}, 1.0), eng, presets, live)
        n += bridge.apply(r.route(snd(step, step=5, rel=[-300.0, 0.0, 0.0]), 2.0), eng, presets, live)
        e = live[f"snd:enemy_heavy_step#{step:X}"]
        assert n == 2 and e.pan == -1.0 and e.y_override is None and e.pos_override is None
        bridge.apply(r.tick(5.0), eng, presets, live)
        assert live == {} and len(eng.effects) >= 1
    finally:
        eng.stop()


def test_dedupe_modes():
    step = sound_id("enemy_heavy_step", world=True)
    for mode, expect in (("on", 1), ("direction", 2), ("off", 3)):
        r = bridge.Router(SOUNDS, PROCS, MAP, dedupe=mode)
        n = sum(len(r.route(snd(step, step=st, rel=[x, 0.0, 0.0]), 1.0 + k * 0.01))
                for k, (st, x) in enumerate([(1, -300.0), (10, 300.0), (20, 300.0)]))
        assert n == expect, mode  # direction: left + right play, the second right one is a repeat


def test_map_y_is_optional():
    assert MAP["act:slide"]["y"] == 0.3 and MAP["act:damage"]["y"] is None  # hit_left rows keep their side


def test_boat_only_while_link_on_boat_sailing():
    r = router()
    go, wave, pirate = by_name("JA_SE_SHIP_GO_NORMAL"), by_name("JA_SE_SHIP_WAVE_S"), by_name("JA_SE_OBJ_PIRATE_CRUISE")
    assert r.route(snd(go, step=1), 0.0) == []  # Link not on the boat
    assert r.route(snd(pirate, step=2, rel=[0.0, 0.0, 500.0]), 0.1) == []  # other ship: never
    r.route({"kind": 30, "proc": proc_id("act:SHIP_STEER"), "prev": 4, "step": 3}, 1.0)
    acts = r.route(snd(go, step=10), 1.1)
    assert [(a[0], a[1]) for a in acts] == [("play", "onboard:boat")]
    assert r.route(snd(wave, step=11), 1.15) == []  # second sailing sound keeps the same effect
    assert r.route(snd(pirate, step=12, rel=[0.0, 0.0, 500.0]), 1.2) == []
    acts = r.route({"kind": 30, "proc": proc_id("act:SHIP_GET_OFF"), "prev": 0, "step": 20}, 2.0)
    assert ("release", "onboard:boat") not in acts  # SHIP_GET_OFF is still in the boat group
    wait = next(i for i, (n, _) in PROCS.items() if n == "WAIT")
    acts = r.route({"kind": 30, "proc": wait, "prev": 0, "step": 30}, 2.5)
    assert ("release", "onboard:boat") in acts  # off the boat
    assert r.route(snd(go, step=40), 2.6) == []


def test_animation_sound_routes_like_a_sound_start():
    r = router()
    walk = by_name("JA_SE_LK_FT_WALK")
    acts = r.route({"kind": 7, "id": walk, "step": 10, "info": 3, "flag": 0, "rel": [0.0, 0.0, 0.0]}, 0.0)
    assert [(a[0], a[2]["preset"]) for a in acts if a[0] == "play"] == [("play", "step_grass")]
    acts = r.route({"kind": 7, "id": walk, "step": 18, "info": 3, "flag": 0, "rel": [0.0, 0.0, 0.0]}, 0.27)
    assert [a[0] for a in acts] == ["play"]  # next step (8 logic steps later) plays again


def test_apply_pins_body_events_and_balances_directional_ones():
    from workstation import sc2026 as sc
    from workstation.effects import load_presets
    from workstation.engine import HapticEngine, Settings
    eng, presets, live = HapticEngine(sc.LogSink(), Settings()), load_presets(), {}
    row = {"preset": "step_grass", "mode": "once", "y": 0.3, "hold_s": 0.1}
    bridge.apply([("play", "a", row, (None, 0.3), 1.0)], eng, presets, live)
    assert live["a"].pos_override == (0.0, 0.3) and live["a"].pan is None
    bridge.apply([("play", "b", row, (0.8, 0.3), 0.5)], eng, presets, live)
    assert live["b"].pos_override is None and live["b"].pan == 0.8
    bridge.apply([("play", "c", dict(row, preset="hit_left", y=None), (None, None), 1.0)], eng, presets, live)
    assert live["c"].pos_override is None and live["c"].pan is None  # keeps its side


def test_steps_pick_the_ground_type_row():
    r = router()
    walk = by_name("JA_SE_LK_FT_WALK")
    step = lambda info, s, t: r.route({"kind": 7, "id": walk, "step": s, "info": info, "flag": 0, "rel": None}, t)
    pre = lambda acts: [a[2]["preset"] for a in acts if a[0] == "play"]
    assert pre(step(21, 10, 0.0)) == ["step_sand"]
    assert pre(step(2, 20, 0.5)) == ["step_stone_hit"]
    assert pre(step(3, 30, 1.0)) == ["step_grass"]  # no row for short grass: the plain sound row


def test_control_message_sets_and_saves_intensity(tmp_path):
    from workstation import sc2026 as sc
    from workstation.engine import HapticEngine, Settings
    eng, settings, f = HapticEngine(sc.LogSink(), Settings()), {}, tmp_path / "s.json"
    assert not bridge.control({"kind": 0, "id": 1}, eng, settings, f)
    assert bridge.control({"cmd": "haptics", "intensity": 0.4}, eng, settings, f) and eng.s.intensity == 0.4
    assert bridge.control({"cmd": "haptics", "step": -0.5}, eng, settings, f) and eng.s.intensity == 0.0
    assert bridge.control({"cmd": "haptics", "step": 0.3}, eng, settings, f)
    assert bridge.load_settings(f) == {"intensity": 0.3}


def test_hits_by_link_scale_with_damage_and_kill_is_separate():
    r = router()
    hit = lambda dmg, dead, s, t, x=-200.0: r.route({"kind": 8, "step": s, "damage": dmg, "dead": dead, "by_link": 1,
                                                     "on_link": 0, "rel": [x, 0.0, 200.0]}, t)
    a = [x for x in hit(1, 0, 10, 0.0) if x[0] == "play"][0]
    assert a[2]["preset"] == "step_thump_hit" and abs(a[4] - 0.8) < 1e-9 and a[3][0] < 0  # damage 1, target left
    b = [x for x in hit(4, 1, 20, 1.0) if x[0] == "play"][0]
    assert b[2]["preset"] == "hit_kill" and b[4] == 1.0
    assert r.route({"kind": 8, "step": 30, "damage": 2, "dead": 0, "by_link": 0, "on_link": 0,
                    "rel": [0.0, 0.0, 300.0]}, 2.0) == []  # enemy hits something else: no effect


def test_environment_drives_rain_and_wind():
    from workstation import sc2026 as sc
    from workstation.effects import load_presets
    from workstation.engine import HapticEngine, Settings
    r, eng, presets, live = router(), HapticEngine(sc.LogSink(), Settings()), load_presets(), {}
    acts = r.route({"kind": 40, "step": 1, "rain": 125, "wind": 0.7, "rel": [800.0, 0.0, 0.0]}, 0.0)
    assert acts == [("env", {"rain": 0.5, "wind": 0.7, "wind_pan": -1.0})]  # blows to the right = from the left
    rain = r.route(snd(by_name("JA_SE_ATM_RAIN_HARD") or sound_id("rain_weather"), step=5, rel=[0.0, 0.0, 0.0]), 0.1)
    bridge.apply(rain, eng, presets, live, env=r.env)
    e = next(iter(live.values()))
    assert e.drive == 0.5
    bridge.apply(r.route({"kind": 40, "step": 20, "rain": 250, "wind": 0.7, "rel": None}, 1.0), eng, presets, live)
    assert e.drive == 1.0  # live update


def test_map_mix_columns_valid():
    for key, row in bridge.load_map().items():
        for c in bridge.MIX_COLS:
            assert row[c] in bridge.MIX_VALUES[c], (key, c, row[c])
        assert (row["type"] == "loop") <= (row["mode"] == "hold"), key  # a loop is always held


def test_focus_mixer_control_and_row_data_on_effects(tmp_path):
    from workstation import sc2026 as sc
    from workstation.effects import load_presets
    from workstation.engine import HapticEngine, Settings
    import haptics_ctl
    eng, settings, f = HapticEngine(sc.LogSink(), Settings()), {}, tmp_path / "s.json"
    assert bridge.control(haptics_ctl.message("mix", "on"), eng, settings, f) and eng.s.mix
    assert bridge.control(haptics_ctl.message("slots", "3"), eng, settings, f) and eng.s.mix_slots == 3
    assert bridge.load_settings(f) == {"mix": True, "mix_slots": 3}
    assert bridge.control(haptics_ctl.message("0.5"), eng, settings, f) and eng.s.intensity == 0.5 and eng.s.mix
    r, live = router(), {}
    acts = r.route({"kind": 8, "step": 5, "damage": 1, "dead": 0, "by_link": 1, "on_link": 0,
                    "rel": [0.0, 0.0, 300.0]}, 0.0)
    bridge.apply(acts, eng, load_presets(), live)
    e = next(iter(live.values()))
    assert e.mix == {"cat": "player", "meta": "direct", "type": "static", "freq": "med", "prio": "P0"}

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
    return next(i for i, (c, _, w) in SOUNDS.items() if c == cls and (world is None or w == world))


def proc_id(key):
    what = key.split(":", 1)[1]
    return next(i for i, (n, g) in PROCS.items() if what in (n, g))


def snd(i, step=100, rel=None):
    return {"kind": 0, "id": i, "step": step, "rel": rel}


def test_every_map_key_exists_in_the_decomp_tables():
    for key in MAP:
        kind, what = key.split(":", 1)
        if kind == "snd":
            assert any(c == what for c, _, _ in SOUNDS.values()), key
        elif kind == "act":
            assert any(what in (n, g) for n, g in PROCS.values()), key
        else:
            assert key in bridge.VIB_KEY.values(), key


def test_each_mapped_event_plays_its_preset():
    for key, row in MAP.items():
        r = router()
        kind, _ = key.split(":", 1)
        if kind == "snd":
            ev = snd(sound_id(key[4:]), rel=[0.0, 0.0, 500.0])
        elif kind == "act":
            ev = {"kind": 30, "proc": proc_id(key), "prev": 4, "step": 100}
        else:
            ev = {"kind": {v: k for k, v in bridge.VIB_KEY.items()}[key], "step": 100}
        acts = r.route(ev, 0.0)
        assert [(a[0], a[2]["preset"]) for a in acts] == [("play", row["preset"])], key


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
    assert sum(len(a) for a in acts) == 1 and acts[0][0][3] == (0.0, 1.0)  # centred, pads
    assert r.tick(110 / 30 + 0.1) == []
    assert r.tick(110 / 30 + 0.5) == [("release", f"snd:rain_weather#{rain:X}")]


def test_once_releases_after_hold_s():
    r = router()
    land = next(i for i, (n, _) in PROCS.items() if n == "LAND")
    (_, tag, row, _), = r.route({"kind": 30, "proc": land, "prev": 4, "step": 1}, 1.0)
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
    (_, _, row, pos), = r.route({"kind": 30, "proc": dmg, "prev": 4, "step": 1}, 1.0)
    assert row["preset"] == "hit_left" and pos == (0.0, row["y"])


def test_quake_holds_until_stop_quake():
    r = router()
    assert r.route({"kind": 11, "pattern": 3, "flags": 0, "step": 1}, 1.0)[0][1] == "vib:quake"
    assert r.tick(9.0) == []  # no gap release for quakes
    assert r.route({"kind": 13, "flags": 0, "step": 2}, 9.0) == [("release", "vib:quake")]


def test_apply_with_dry_engine():
    sink, eng, presets = bridge.open_engine(dry=True)
    try:
        assert {r["preset"] for r in MAP.values()} <= presets.keys()
        r, live = router(), {}
        land = next(i for i, (n, _) in PROCS.items() if n == "LAND")
        step = sound_id("enemy_heavy_step", world=True)
        n = bridge.apply(r.route({"kind": 30, "proc": land, "prev": 4, "step": 1}, 1.0), eng, presets, live)
        n += bridge.apply(r.route(snd(step, step=5, rel=[-300.0, 0.0, 0.0]), 2.0), eng, presets, live)
        assert n == 2 and live[f"snd:enemy_heavy_step#{step:X}"].pos_override == (-1.0, 0.0)
        bridge.apply(r.tick(5.0), eng, presets, live)
        assert live == {} and len(eng.effects) >= 1
    finally:
        eng.stop()

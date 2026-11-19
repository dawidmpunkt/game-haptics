import json
import math

import numpy as np

from workstation import dsp, sc2026 as sc
from workstation.effects import PRESET_DIR, load_presets
from workstation.engine import HapticEngine, Settings
from workstation.spatial import Path, gains


def test_ulaw_known_values():
    assert dsp.ulaw_encode(np.array([0.0])) == b"\xff"
    assert dsp.ulaw_encode(np.array([1.0])) == b"\x80"
    assert dsp.ulaw_encode(np.array([-1.0])) == b"\x00"


def test_ulaw_roundtrip():
    x = np.linspace(-0.9, 0.9, 101)
    y = dsp.ulaw_decode(dsp.ulaw_encode(x))
    assert np.max(np.abs(x - y)) < 0.03


def test_report_sizes_and_orderings():
    assert len(sc.rpt_tone(sc.PL, 170, 100)) == 10
    assert sc.rpt_tone(sc.GL, 170, 100)[1] == 3
    assert sc.rpt_pulse(sc.PL, 4000)[1] == 1  # 0x81 swaps pads
    assert sc.rpt_pulse(sc.PR, 4000)[1] == 0
    assert sc.rpt_command(sc.PR, sc.CMD_CLICK)[1] == 1
    assert sc.rpt_stream_cfg(sc.GL, True, 8) == bytes([0x86, 2, 0, 8])
    assert sc.rpt_stream_cfg("pads", True, 9) == bytes([0x86, 2, 5, 9])
    r = sc.rpt_push_grips(b"\x01" * 31, b"\x02" * 31)
    assert len(r) == 64 and r[1] == 31 and r[2] == 1 and r[33] == 2
    # push selector ≠ 0x86 target on stock fw
    assert sc.rpt_push_partial(sc.PR, b"\x00" * 61)[:3] == bytes([0x89, 61, 5])
    assert sc.rpt_push_partial(sc.GR, b"\x00" * 61)[2] == 4
    assert sc.rpt_push_partial(sc.PR, b"\x00" * 61, sc.PUSH_FIXED)[2] == 4
    assert sc.rpt_push_partial(sc.GR, b"\x00" * 61, sc.PUSH_FIXED)[2] == 1
    assert sc.fmt(sc.ENC_ULAW, 4000) == 9
    assert sc.rpt_command("pads", sc.CMD_CLICK, 99)[3] == 24  # gain clamp


def test_status_parse():
    act, bits = sc.parse_status(bytes([0x44, 1, 0b100100]))
    assert act == sc.GR and bits == {"need_data", "cfg_ok"}


def test_gains_energy_and_corners():
    for x in (-1, -0.3, 0, 0.7, 1):
        for y in (0, 0.4, 1):
            g = gains(x, y)
            assert math.isclose(sum(v * v for v in g.values()), 1.0, rel_tol=1e-9)
    g = gains(-1, 1)
    assert g[sc.PL] > 0.99 and g[sc.GR] < 1e-9


def test_path_interp():
    p = Path([[0, -1, 1], [1, 1, 0]])
    assert p.at(0.5) == (0.0, 0.5)


def test_all_presets_render_dry():
    presets = load_presets()
    assert len(presets) >= 15
    for name, p in presets.items():
        eng = HapticEngine(sc.LogSink(), Settings(), record=True)
        e = eng.play(p, seed=1)
        eng.render_offline(0.6)
        e.release()
        eng.render_offline(1.5)
        total = sum(float(np.sum(np.abs(np.concatenate(eng.rec[a])))) for a in sc.ACTUATORS)
        assert total > 0 or eng.voice_log, name
        for a in sc.ACTUATORS:
            assert np.all(np.isfinite(np.concatenate(eng.rec[a]))), name


def test_spatial_toggle_and_mask():
    p = json.loads((PRESET_DIR / "hit_left.json").read_text())
    eng = HapticEngine(sc.LogSink(), Settings(), record=True)
    eng.play(p, seed=1)
    eng.render_offline(0.2)
    lvl = {a: float(np.sum(np.concatenate(eng.rec[a]) ** 2)) for a in sc.ACTUATORS}
    assert lvl[sc.GL] > 10 * lvl[sc.GR]  # left hit is left
    assert any(k == "strong" for _, k, _ in eng.voice_log)


def test_voice_reports_pad_click_and_grip_pulse():
    eng = HapticEngine(sc.LogSink(), Settings())
    reps = eng.voice_reports("click", gains(0, 0.5), 0, {})
    ids = sorted(r[0] for r in reps)
    assert ids == [0x81, 0x81, 0x82, 0x82]


def test_play_gain_scales_pcm():
    from workstation.effects import EffectInst
    p = json.loads((PRESET_DIR / "machinery.json").read_text())
    o1 = EffectInst(p, 1).render(4096, 0.5)[0]
    o2 = EffectInst(p, 1, gain=0.5).render(4096, 0.5)[0]
    for a in sc.ACTUATORS:
        assert np.allclose(o2[a], 0.5 * o1[a])
    assert any(np.any(o1[a]) for a in sc.ACTUATORS)
    eng = HapticEngine(sc.LogSink(), Settings())
    assert eng.play(p, gain=0.25).gain == 0.25


def test_play_gain_lowers_voice_db():
    from workstation.effects import EffectInst
    p = json.loads((PRESET_DIR / "hit_left.json").read_text())
    v1 = EffectInst(p, 1).render(1024, 0.5)[1]
    v2 = EffectInst(p, 1, gain=0.5).render(1024, 0.5)[1]
    assert v1 and len(v1) == len(v2)
    for a, b in zip(v1, v2):
        assert math.isclose(b[3], a[3] + 20 * math.log10(0.5), abs_tol=1e-9)


# --- review round 2 (2026-11-18): curves, cos envelope, am_phase, ducking -------------------------------
def _render(preset, seconds):
    from workstation.effects import EffectInst
    inst = EffectInst(preset, seed=1)
    out = {}
    for _ in range(int(seconds * 100)):
        o, _v = inst.render(80, 0.5)
        for a, v in o.items():
            out.setdefault(a, []).append(v)
    return {a: np.concatenate(v) for a, v in out.items()}


def _rms(x, a, b):
    return float(np.sqrt(np.mean(x[int(a * 8000):int(b * 8000)] ** 2)))


def test_curve_param_interpolates_in_layer_time():
    from workstation.effects import val
    c = ["curve", [[0, 100], [1, 200]]]
    assert val(c, 0.5, 0.5) == 150 and val(c, 0.5, 5) == 200 and val(c, 0.5, -1) == 100


def test_cos_envelope_smooth_and_same_end_points():
    from workstation.effects import env_gain
    t = np.linspace(0, 0.3, 301)
    lin = env_gain(t, {"a": 0.1, "r": 0.1}, 0.2, None)
    cos = env_gain(t, {"a": 0.1, "r": 0.1, "shape": "cos"}, 0.2, None)
    assert cos[0] == 0 and abs(cos[100] - 1) < 1e-9 and cos[-1] < 1e-9
    assert cos[10] < lin[10]  # slow start
    assert np.max(np.abs(np.diff(cos, 2))) < np.max(np.abs(np.diff(lin, 2)))  # no slope corners


def test_am_phase_shifts_modulation():
    from workstation.effects import Tone
    a = Tone({"freq": 50, "am_hz": 1, "am_depth": 1}, np.random.default_rng(0)).render(0, 8000, 0.5)
    b = Tone({"freq": 50, "am_hz": 1, "am_depth": 1, "am_phase": 0.5}, np.random.default_rng(0)).render(0, 8000, 0.5)
    assert abs(np.max(np.abs(a[:400])) - np.max(np.abs(b[4000:4400]))) < 0.05  # half a period later


def test_layer_duck_pushes_down_while_key_plays():
    bed = {"gen": "tone", "p": {"freq": 40}, "pos": {"x": 0, "y": 0}, "dur": None}
    key = {"gen": "tone", "p": {"freq": 80}, "pos": {"x": 0, "y": 0}, "start": 0.5, "dur": 0.5, "env": {"a": 0.001}}
    ducked = dict(bed, duck={"by": 2, "depth_db": -12, "attack_ms": 5, "release_ms": 50})
    bed_only = _render({"layers": [bed]}, 1.6)["grip_l"]
    d = _render({"layers": [ducked, key]}, 1.6)["grip_l"] - _render({"layers": [key]}, 1.6)["grip_l"]
    assert abs(_rms(d, 0.1, 0.4) - _rms(bed_only, 0.1, 0.4)) < 1e-9  # untouched before the key
    assert _rms(d, 0.6, 0.9) < 0.4 * _rms(bed_only, 0.6, 0.9)  # pushed down under the key (-12 dB floor)
    assert abs(_rms(d, 1.3, 1.6) - _rms(bed_only, 1.3, 1.6)) < 0.02  # released again


def test_priority_ducks_lower_effects_and_releases():
    e = HapticEngine(sc.open_sink(None, dry=True), Settings(eq=False, limiter_drive=0.0), record=True)
    bed = {"layers": [{"gen": "tone", "p": {"freq": 40}, "pos": {"x": 0, "y": 0}, "dur": None}]}
    bolt = {"priority": 2, "duck_others": {"depth_db": -12, "attack_ms": 5, "release_ms": 100},
            "layers": [{"gen": "tone", "p": {"freq": 45}, "pos": {"x": 0, "y": 0}, "dur": 0.3}]}
    e.play(bed, seed=1)
    for k in range(40):
        e.render_block(k * 0.01)
    before = float(np.sqrt(np.mean(np.concatenate(e.rec["grip_l"][-10:]) ** 2)))
    e.play(bolt, seed=1)
    for k in range(40, 60):
        e.render_block(k * 0.01)
    assert e.prio_duck  # ducker active while the bolt plays
    for k in range(60, 260):
        e.render_block(k * 0.01)
    assert not e.prio_duck  # released and removed after the bolt
    after = float(np.sqrt(np.mean(np.concatenate(e.rec["grip_l"][-10:]) ** 2)))
    assert abs(after - before) < 0.01


def test_presets_duck_keys_valid():
    for name, p in load_presets(PRESET_DIR).items():
        for i, L in enumerate(p["layers"]):
            if L.get("duck"):
                k = L["duck"]["by"] - 1
                assert 0 <= k < len(p["layers"]) and k != i and not p["layers"][k].get("voice"), name


# --- direction (2026-11-18): balance on top of layer positions, sweep mirroring ---------------------------
def test_balance_laws():
    from workstation.effects import balance
    l, r = balance(0)
    assert abs(l - 1) < 1e-9 and abs(r - 1) < 1e-9
    l, r = balance(-1)
    assert abs(l - math.sqrt(2)) < 1e-9 and abs(r) < 1e-9
    assert balance(-1, "constant_sum") == (1.0, 0.0) and balance(0.5, "constant_sum") == (0.5, 1.0)


def _energy(preset, pan=None, law="equal_power", y=None, seconds=0.6):
    from workstation.effects import EffectInst
    inst = EffectInst(preset, seed=3)
    inst.pan, inst.pan_law, inst.y_override = pan, law, y
    acc = {}
    for _ in range(int(seconds * 100)):
        o, _v = inst.render(80, 0.5)
        for a, v in o.items():
            acc[a] = acc.get(a, 0.0) + float(np.sum(v * v))
    return acc


def test_pan_keeps_layer_height_and_balances_grains():
    tone_pads = {"layers": [{"gen": "tone", "p": {"freq": 200}, "pos": {"x": 0, "y": 1.0}, "dur": 0.5}]}
    c, left = _energy(tone_pads), _energy(tone_pads, pan=-1.0)
    assert c["grip_l"] < 1e-6 and left["grip_l"] < 1e-6  # still on the pads (height kept)
    assert left["pad_r"] < 1e-9 and abs(left["pad_l"] / c["pad_l"] - 2.0) < 1e-6  # +3 dB left, right silent
    grains = {"layers": [{"gen": "grains", "p": {"rate": 200, "x": [-1, 1], "y": [0, 1]}, "dur": 0.5}]}
    gr = _energy(grains, pan=1.0, law="constant_sum")
    assert gr["grip_l"] < 1e-9 and gr["pad_l"] < 1e-9 and gr["pad_r"] > 0  # grains follow the balance too
    y0 = _energy(tone_pads, y=0.0)
    assert y0["pad_l"] < 1e-6 and y0["grip_l"] > 0  # explicit height override


def test_sweep_mirrors_and_centres():
    p = {"directional": "sweep", "layers": [{"gen": "tone", "p": {"freq": 60}, "pos": {"x": -1, "y": 0}, "dur": 0.5}]}
    left, right, ahead = _energy(p, pan=-0.8), _energy(p, pan=0.8), _energy(p, pan=0.1)
    assert left["grip_r"] < 1e-9 and right["grip_l"] < 1e-9  # mirrored, no extra balance
    assert abs(ahead["grip_l"] - ahead["grip_r"]) < 1e-6  # ahead/behind: centred


def test_limiter_peaks_meter():
    eng = HapticEngine(sc.LogSink(), Settings())
    pre = load_presets()["thunder_bolt"]
    eng.play(pre, seed=1, gain=0.02)
    eng.render_offline(0.5)
    quiet = eng.limiter_peaks(reset=True)
    assert all(v is None or v < 0 for v in quiet.values())
    assert eng.limiter_peaks() == {a: None for a in quiet}  # reset
    eng.play(pre, seed=1, gain=8.0)
    eng.render_offline(0.5)
    assert max(v for v in eng.limiter_peaks().values() if v is not None) > 0


# --- hits generator, floor, ramps (2026-11-18 round 5) -------------------------------------------
from workstation.effects import SR, EffectInst, Hits


def _render(preset, secs, gain=1.0, seed=3):
    e = EffectInst(preset, seed=seed, gain=gain)
    blocks = [e.render(80, 0.5)[0] for _ in range(int(secs * SR / 80))]
    return {a: np.concatenate([b[a] for b in blocks]) for a in sc.ACTUATORS}


def _onsets(x, thr=0.05, gap_s=0.05):
    """Hit onset times: first sample above thr after >= gap_s below it (envelope = |x|)."""
    above, out, last = np.abs(x) > thr, [], -1e9
    for i in np.nonzero(above)[0]:
        if i - last > gap_s * SR:
            out.append(i / SR)
        last = i
    return out


def _zc_freq(x):
    z = np.nonzero(np.diff(np.signbit(x)))[0]
    return SR / np.mean(np.diff(z)) / 2 if len(z) > 2 else 0.0


def test_hits_pitch_drop_and_onsets():
    h = Hits({"at": [0.0], "freq": 110, "f_end": 50, "dur": 0.12, "decay": 1.0, "gain_jitter": [0, 0], "y": 0},
             np.random.default_rng(0))
    x = np.concatenate([h.render_multi(i * 0.01, 80, 0)["grip_l"] for i in range(13)])
    assert _zc_freq(x[:240]) > 90 and _zc_freq(x[720:960]) < 65  # exponential glide 110 -> 50 Hz
    pre = {"layers": [{"gen": "hits", "p": {"at": [0.05], "freq": 110, "f_end": 50, "dur": 0.12, "decay": 0.035,
                                            "doublet_s": 0.18, "doublet_gain": 0.7, "gain_jitter": [0, 0], "y": 0},
                       "dur": 0.5}]}
    g = np.abs(_render(pre, 0.5)["grip_l"])
    on = _onsets(g, gap_s=0.03)
    assert len(on) == 2 and abs(on[0] - 0.05) < 0.005 and abs(on[1] - 0.23) < 0.005
    pk = [g[int(t * SR):int(t * SR) + 200].max() for t in on]
    assert 0.6 < pk[1] / pk[0] < 0.8


def test_hits_partial_on_pads_and_rate():
    pre = {"layers": [{"gen": "hits", "p": {"at": [0], "freq": 95, "f_end": 95, "dur": 0.3, "decay": 0.2,
                                            "partial": 2.76, "partial_gain": 0.35, "y": 0, "partial_y": 1,
                                            "gain_jitter": [0, 0]}, "dur": 0.35}]}
    o = _render(pre, 0.3)
    assert abs(_zc_freq(o["grip_l"]) - 95) < 6 and abs(_zc_freq(o["pad_l"]) - 262) < 15  # generic test values
    pre = {"layers": [{"gen": "hits", "p": {"rate": 4, "freq": 150, "dur": 0.03, "decay": 0.01, "y": 0}}]}
    onsets = len(_onsets(_render(pre, 2.0)["grip_l"], gap_s=0.08))
    assert 7 <= onsets <= 9  # 4/s over 2 s, first at t=0


def test_floor_grips_only_duller_and_softer_far():
    pre = {"floor": True, "layers": [{"gen": "noise", "p": {"lp": 250, "hp": 20}, "pos": {"x": 0, "y": 1}, "dur": 0.4,
                                      "env": {"a": 0.001}}]}
    near, far = _render(pre, 0.4, 1.0), _render(pre, 0.4, 0.15)
    assert np.max(np.abs(near["pad_l"])) < 1e-9  # y forced to the grips
    def hf(x):
        sp = np.abs(np.fft.rfft(x)); f = np.fft.rfftfreq(len(x), 1 / SR)
        return sp[f > 150].sum() / sp.sum()
    assert hf(far["grip_l"]) < 0.5 * hf(near["grip_l"])
    head = slice(0, int(0.01 * SR))
    assert np.max(np.abs(far["grip_l"][head])) < 0.4 * np.max(np.abs(near["grip_l"][head])) * 0.15 + 1e-9


def test_layer_gain_change_is_ramped():
    pre = {"layers": [{"gen": "tone", "p": {"freq": 100}, "pos": {"x": 0, "y": 0}}]}
    e = EffectInst(pre, seed=1)
    e.render(80, 0.5)
    e.layers[0].gain = 0.0  # GUI mute
    x = e.render(80, 0.5)[0]["grip_l"]
    assert np.max(np.abs(x[:10])) > 0.1 and np.max(np.abs(x[-5:])) < 0.1  # fades over the block, no hard cut


def test_intensity_scales_ramps_and_mutes():
    pre = {"layers": [{"gen": "tone", "p": {"freq": 100}, "pos": {"x": 0, "y": 0}, "dur": 2.0,
                       "env": {"a": 0.001}}, {"voice": "click", "at": [0.3], "pos": {"x": 0, "y": 1}}]}
    def run(intensity, change=None):
        eng = HapticEngine(sc.LogSink(), Settings(eq=False, limiter_drive=0.0, intensity=intensity), record=True)
        eng.play(pre, seed=1)
        eng.render_offline(0.2)
        if change is not None:
            eng.s.intensity = change
        eng.render_offline(0.4)
        return np.concatenate(eng.rec["grip_l"]), len(eng.voice_log)
    full, v_full = run(1.0)
    half, _ = run(0.5)
    assert abs(np.max(np.abs(half)) / np.max(np.abs(full)) - 0.5) < 0.02
    mute, v_mute = run(0.0)
    assert np.max(np.abs(mute)) == 0 and v_full >= 1 and v_mute == 0
    step, _ = run(1.0, change=0.0)
    i = int(0.2 * 8000)  # first block after the change: ramps down, no hard cut
    assert np.max(np.abs(step[i:i + 40])) > 0.05 and np.max(np.abs(step[i + 80:])) == 0

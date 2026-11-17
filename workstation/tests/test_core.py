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

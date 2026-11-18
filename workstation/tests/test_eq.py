import struct

import numpy as np

from workstation import sc2026 as sc
from workstation.eq import Curves, EqChain, FracResampler, fit_peq, peaking, sos_db
from workstation.sc2026 import GL, PL


def test_peq_fit_matches_curve():
    c = Curves()
    assert c.ok
    for act in (GL, PL):
        f, t, band = c.target(act, -12, 1.0)
        peq = fit_peq(f, t, 8000)
        r = sos_db(np.array([peaking(*p, 8000) for p in peq]), f, 8000)
        sel = (f >= band[0]) & (f <= band[1])
        assert np.sqrt(np.mean((t - r)[sel] ** 2)) < 1.5


def test_eq_depth_zero_is_identity():
    ch = EqChain(Curves(), 8000, -12, 0.0)
    x = np.random.default_rng(0).standard_normal(160)
    assert np.allclose(ch(GL, x), x)


def test_resampler_rate_and_pitch():
    fs_out = 4000 * sc.PAD_CLOCK
    rs = FracResampler(8000, fs_out)
    t = np.arange(8000 * 2) / 8000
    x = np.sin(2 * np.pi * 263 * t)
    y = np.concatenate([rs(x[i:i + 80]) for i in range(0, len(x), 80)])
    assert abs(len(y) - 2 * fs_out) <= 2
    seg = y[len(y) // 2:]
    spec = np.abs(np.fft.rfft(seg * np.hanning(len(seg))))
    f_peak = np.argmax(spec) * fs_out / len(seg)
    assert abs(f_peak - 263) < 2


def test_pad_tone_frequency_compensated():
    f_pad = struct.unpack("<BBbHHHB", sc.rpt_tone(PL, 263, 100))[3]
    f_grip = struct.unpack("<BBbHHHB", sc.rpt_tone(GL, 263, 100))[3]
    assert f_grip == 263
    assert f_pad == round(263 / sc.PAD_CLOCK)


def test_engine_eq_on_off_dry():
    from workstation.effects import load_presets
    from workstation.engine import HapticEngine, Settings
    lv = {}
    for on in (False, True):
        e = HapticEngine(sc.LogSink(), Settings(eq=on), record=True)
        e.play(load_presets()["rain_heavy"], seed=1)
        for i in range(100):
            e.render_block(i * 0.01)
        x = np.concatenate(e.rec[PL])
        assert np.all(np.isfinite(x))
        lv[on] = np.sqrt(np.mean(x * x))
    # level-matched: within 6 dB
    assert abs(20 * np.log10(lv[True] / lv[False])) < 6


def test_stock_fw_pads_mono_selector5():
    from workstation.effects import load_presets
    from workstation.engine import HapticEngine, Settings
    sink = sc.LogSink()
    sink.pr_fixed, sink.push_table = False, sc.PUSH_STOCK
    e = HapticEngine(sink, Settings())
    e.play(load_presets()["rain_heavy"], seed=1)
    for i in range(20):
        e.render_block(i * 0.01)
    e._send_stream(e.pads, 1e9, grips=False)
    sel = {r[2] for _, r in sink.reports if r[0] == 0x89}
    assert sel == {5}


def test_reboot_feature_report():
    assert sc.FEATURE_REBOOT[:2] == bytes([0x01, 0x95]) and len(sc.FEATURE_REBOOT) == 64
    assert sc._hidiocsfeature(64) == 0xC0404806


def test_grip_cap_removes_boost_above_cap():
    f = np.array([60.0, 150.0, 300.0, 600.0])
    plain, capped = EqChain(Curves(), 8000, -12, 0.5), EqChain(Curves(), 8000, -12, 0.5, grip_cap_hz=150)
    a = sos_db(plain.sos[GL], f, 8000)
    b = sos_db(capped.sos[GL], f, 8000)
    assert b[3] < a[3] - 1.0 and b[3] <= b[1] + 1.5  # no rise above 150 Hz beyond ~the 150 Hz value
    assert np.allclose(sos_db(plain.sos[PL], f, 8000), sos_db(capped.sos[PL], f, 8000))  # pads untouched


def test_knee_limit_linear_below_knee_bounded_above():
    from workstation.dsp import knee_limit, soft_clip
    g0 = 1.5 / np.tanh(1.5)
    x = np.linspace(-0.8 / g0, 0.8 / g0, 101)
    assert np.allclose(knee_limit(x, 1.5, 0.8), x * g0)  # linear, same small-signal gain as soft_clip
    assert np.allclose(knee_limit(x[50:52] * 1e-3, 1.5, 0.8), soft_clip(x[50:52] * 1e-3, 1.5), rtol=1e-5)
    big = np.linspace(0, 10, 1001)
    y = knee_limit(big, 1.5, 0.8)
    assert np.all(y <= 1.0) and np.all(np.diff(y) >= 0)  # bounded, monotonic
    assert np.max(np.abs(np.diff(y))) < 0.02  # continuous across the knee

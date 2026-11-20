"""Meta .haptic import (workstation/haptic_clip.py, generator "haptic")."""
import numpy as np

from workstation import haptic_clip as hc
from workstation import sc2026 as sc
from workstation.engine import HapticEngine, Settings

SR = 8000
# spec example (facebook/meta-haptics-sdk resources/haptic-file-spec.md, "More Detailed Example")
SPEC = {"version": {"major": 1, "minor": 0, "patch": 0}, "metadata": {},
        "signals": {"continuous": {"envelopes": {
            "amplitude": [{"time": 0.0, "amplitude": 0.0},
                          {"time": 0.05, "amplitude": 0.7, "emphasis": {"amplitude": 1.0, "frequency": 1.0}},
                          {"time": 0.1, "amplitude": 1.0}],
            "frequency": [{"time": 0.0, "frequency": 0.9}, {"time": 0.07, "frequency": 0.7},
                          {"time": 0.1, "frequency": 0.0}]}}}}


def clip(amp, freq=(), emph=()):
    a = [{"time": t, "amplitude": v} for t, v in amp]
    for t, ea, ef in emph:
        a.append({"time": t, "amplitude": float(np.interp(t, *zip(*amp))), "emphasis": {"amplitude": ea, "frequency": ef}})
    a.sort(key=lambda b: b["time"])
    return {"version": {"major": 1, "minor": 0, "patch": 0}, "metadata": {},
            "signals": {"continuous": {"envelopes": {"amplitude": a,
                                                     "frequency": [{"time": t, "frequency": f} for t, f in freq]}}}}


def zc_hz(y):
    s = np.signbit(y)
    return np.count_nonzero(s[1:] != s[:-1]) / 2 / (len(y) / SR)


def test_spec_example_parses():
    c = hc.load(SPEC)
    assert c["length"] == 0.1 and c["emph"] == [(0.05, 1.0, 1.0)] and len(c["freq"]) == 3
    y = hc.render(c, SR, hc.ACF["grip"])
    # Meta's renderer.c returns continuous + emphasis unclamped: peak <= 1 + ducked continuous (our limiter follows)
    assert len(y) == 800 and np.max(np.abs(y)) <= 1.0 + hc.ACF["grip"]["continuous"]["emphasis_ducking"] + 1e-9


def test_continuous_frequency_and_amplitude_mapping():
    acf = hc.ACF["grip"]["continuous"]
    y = hc.render(hc.load(clip([(0, 0.5), (1.0, 0.5)], [(0, 0.0), (1.0, 0.0)])), SR, hc.ACF["grip"])
    assert abs(zc_hz(y) - acf["frequency_min"]) < 2
    assert abs(np.max(np.abs(y)) - 0.5) < 0.01
    y = hc.render(hc.load(clip([(0, 1), (1.0, 1)], [(0, 1.0), (1.0, 1.0)])), SR, hc.ACF["grip"])
    assert abs(zc_hz(y) - acf["frequency_max"]) < 2
    y = hc.render(hc.load(clip([(0, 1), (1.0, 1)])), SR, hc.ACF["grip"])  # no frequency envelope: middle
    assert abs(zc_hz(y) - (acf["frequency_min"] + acf["frequency_max"]) / 2) < 2


def test_emphasis_burst_duration_frequency_and_ducking():
    e = hc.ACF["grip"]["emphasis"]
    y = hc.render(hc.load(clip([(0, 0.0), (0.5, 0.0)], emph=[(0.1, 1.0, 1.0)])), SR, hc.ACF["grip"])
    on = np.flatnonzero(np.abs(y) > 1e-6)
    assert on[0] == int(0.1 * SR)
    assert abs((on[-1] - on[0] + 1) / SR - e["frequency_max"]["duration_ms"] / 1000) < 2 / SR
    y = hc.render(hc.load(clip([(0, 0.0), (0.5, 0.0)], emph=[(0.1, 1.0, 0.0)])), SR, hc.ACF["grip"])
    on = np.flatnonzero(np.abs(y) > 1e-6)
    assert abs((on[-1] - on[0] + 1) / SR - e["frequency_min"]["duration_ms"] / 1000) < 2 / SR
    # continuous ducked to emphasis_ducking while the burst plays
    c = hc.load(clip([(0, 0.6), (0.5, 0.6)], emph=[(0.2, 0.0, 0.0)]))
    y = hc.render(c, SR, hc.ACF["grip"])
    i = int(0.2 * SR)
    duck = hc.ACF["grip"]["continuous"]["emphasis_ducking"]
    assert abs(np.max(np.abs(y[i:i + 200])) - 0.6 * duck) < 0.02 and np.max(np.abs(y[i + 400:i + 800])) > 0.59


def test_amp_scale_and_freq_shift():
    c = hc.load(clip([(0, 0.5), (1.0, 0.5)], [(0, 0.2), (1.0, 0.2)]))
    base = hc.render(c, SR, hc.ACF["grip"])
    quiet = hc.render(c, SR, hc.ACF["grip"], amp_scale=0.5)
    assert abs(np.max(np.abs(quiet)) / np.max(np.abs(base)) - 0.5) < 0.01
    low = hc.render(c, SR, hc.ACF["grip"], freq_shift=-0.2)
    assert zc_hz(low) < zc_hz(base) - 20


def test_haptic_layer_plays_and_ends_with_the_clip():
    pre = {"layers": [{"gen": "haptic", "p": {"clip": clip([(0, 0.8), (0.3, 0.8)]), "acf": "grip"},
                       "pos": {"x": 0, "y": 0}}]}
    eng = HapticEngine(sc.LogSink(), Settings(eq=False, limiter_drive=0.0), record=True)
    e = eng.play(pre, seed=1)
    eng.render_offline(0.6)
    g = np.concatenate(eng.rec["grip_l"])
    assert np.max(np.abs(g[:int(0.25 * SR)])) > 0.1 and np.max(np.abs(g[int(0.45 * SR):])) == 0
    assert e not in eng.effects

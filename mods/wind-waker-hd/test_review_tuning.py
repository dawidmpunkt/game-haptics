"""Tests for review_tuning.py + carrier phase (own code, 2026-11-18). Run: toolbox run -c haptics python3 -m pytest"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1]))
import review_tuning as rt  # noqa: E402
from workstation.effects import Sweep, Tone  # noqa: E402

P = {"name": "x", "layers": [
    {"gen": "swell", "p": {"freq": 65}, "gain_db": -18, "duck": {"by": 3, "depth_db": -6}},
    {"voice": "click", "at": [0.0]},
    {"gen": "pulses", "p": {"freq": 65}, "gain_db": -10},
    {"gen": "tone", "p": {"freq": 40, "am_hz": 0.5, "am_depth": 0.25}}]}


def test_apply_drops_layers_and_renumbers_duck():
    t = rt.default_tune(P)
    t[1]["on"] = False  # voice dropped -> layer 3 becomes 2
    q, m = rt.apply(P, t)
    assert [L.get("gen") or L.get("voice") for L in q["layers"]] == ["swell", "pulses", "tone"]
    assert q["layers"][0]["duck"]["by"] == 2 and m == {0: 0, 2: 1, 3: 2}
    t[2]["on"] = False  # key layer off -> duck removed
    q, _ = rt.apply(P, t)
    assert "duck" not in q["layers"][0]
    q, m = rt.apply(P, t, keep_off_pcm=True)  # off synth layers kept (GUI mutes them), voice still dropped
    assert len(q["layers"]) == 3 and 2 in m and 1 not in m
    assert P["layers"][0]["duck"]["by"] == 3  # original untouched


def test_apply_offsets_and_note_line():
    t = rt.default_tune(P)
    t[0].update(gain_db=-3.0, delay_ms=20.0, phase=0.5)
    t[3]["am_phase"] = 0.25
    t[1]["phase"] = 0.5  # voice: no carrier -> ignored
    q, _ = rt.apply(P, t)
    L0 = q["layers"][0]
    assert L0["gain_db"] == -21 and L0["start"] == 0.02 and L0["p"]["phase"] == 0.5
    assert q["layers"][3]["p"]["am_phase"] == 0.25 and "p" not in q["layers"][1]
    assert rt.note_line(t).startswith("tuned: L1 -3 dB delay +20 ms phase 0.5")
    assert rt.note_line(rt.default_tune(P)) == ""
    assert rt.merge_note("good\ntuned: L1 -1 dB", "tuned: L1 -3 dB") == "good\ntuned: L1 -3 dB"
    assert rt.merge_note("good\ntuned: L1 -1 dB", "") == "good"


def test_write_preset_keeps_all_layers(tmp_path):
    f = tmp_path / "x.json"
    f.write_text(json.dumps(P))
    t = rt.default_tune(P)
    t[2].update(on=False, gain_db=6.0)
    new = rt.write_preset(f, t)
    assert len(new["layers"]) == 4 and new["layers"][2]["gain_db"] == -4
    assert json.loads(f.read_text()) == new


def test_carrier_phase_half_cycle_cancels():
    rng = np.random.default_rng(0)
    a = Tone({"freq": 65}, rng).render(0, 800, 0.5)
    b = Tone({"freq": 65, "phase": 0.5}, rng).render(0, 800, 0.5)
    assert np.max(np.abs(a + b)) < 1e-9
    s0 = Sweep({"f0": 100, "f1": 200, "dur": 0.1}, rng).render(0, 800, 0.5)
    s1 = Sweep({"f0": 100, "f1": 200, "dur": 0.1, "phase": 0.5}, rng).render(0, 800, 0.5)
    assert np.max(np.abs(s0 + s1)) < 1e-9


def test_sweep_flutter_am():
    rng = np.random.default_rng(0)
    y = Sweep({"f0": 140, "f1": 140, "dur": 1, "am_hz": 11, "am_depth": 0.5}, rng).render(0, 8000, 0.5)
    env = np.array([np.max(np.abs(y[i:i + 80])) for i in range(0, 8000, 80)])
    assert env.min() < 0.6 and env.max() > 0.95  # modulated between 0.5 and 1

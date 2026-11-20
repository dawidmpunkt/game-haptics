"""Meta `.haptic` clips (Meta Haptics Studio exports) rendered on our actuators: generator "haptic".

Ported from facebook/meta-haptics-sdk, https://github.com/facebook/meta-haptics-sdk, commit 80d053a7 (read
2026-11-20), MIT, Copyright (c) Meta Platforms, Inc. and affiliates (notice: THIRD_PARTY_LICENSES.md). Only the parts we
need, as numpy (whole clip rendered once, then sliced per block):
- `core/renderer_c/src/continuous_oscillator.c`: sine with linearly ramped amplitude + frequency
  (frequency 0..1 -> frequency_min..frequency_max, start value 0.5), gain, ducked by `emphasis_ducking` while an
  emphasis is active.
- `core/renderer_c/src/emphasis_oscillator.c`: emphasis = short burst; its frequency 0..1 sets the oscillator
  frequency AND the duration (min..max), the shape is a crossfade (1-f)*shape_min + f*shape_max, gain ramps
  linearly from gain*amp to gain*amp*(1-fade_out_percent/100); a new emphasis restarts the oscillator (phase 0).
- `core/renderer/src/streaming_event.rs`: amplitude scaling (clamped 0..1) and frequency shift (clamped 0..1).
- `core/renderer/src/haptic_file_renderer.rs` / `streaming_event.rs`: breakpoints = linear ramps from one to the
  next; emphasis fires at its breakpoint's time.
- ACF ("actuator configuration", `resources/acf/*.acf`): the settings below. Grips: Meta's `Generic-Console-PCM.acf`
  (VCM f0 65 Hz, close to our grips' 38-71 Hz) with continuous max 150 Hz (our grip EQ cap). Pads: own adaptation
  [own idea] for the 263 Hz pad resonance, kept <= 260 Hz and triangle instead of square (fewer audible harmonics).
Not ported: Android / amplitude-curve render modes, streaming, AHAP, file versions != 1.

Layer: {"gen": "haptic", "p": {"file": "<name>.haptic" (presets/haptic/ or absolute), "acf": "grip"|"pad"|{...},
"amp_scale": 1, "freq_shift": 0}, "pos": ...}. The layer lasts as long as the clip unless "dur" is set.
Location is not in the file (spec: decided at runtime) -> the layer's "pos" places it.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

HAPTIC_DIR = Path(__file__).parent / "presets" / "haptic"

ACF = {
    "grip": {"continuous": {"gain": 1.0, "emphasis_ducking": 0.5, "frequency_min": 20.0, "frequency_max": 150.0},
             "emphasis": {"gain": 1.0, "fade_out_percent": 0.0,
                          "frequency_min": {"output_frequency": 55.0, "duration_ms": 27.0, "shape": "sine"},
                          "frequency_max": {"output_frequency": 130.0, "duration_ms": 20.0, "shape": "square"}}},
    "pad": {"continuous": {"gain": 1.0, "emphasis_ducking": 0.5, "frequency_min": 120.0, "frequency_max": 260.0},
            "emphasis": {"gain": 1.0, "fade_out_percent": 0.0,
                         "frequency_min": {"output_frequency": 150.0, "duration_ms": 20.0, "shape": "sine"},
                         "frequency_max": {"output_frequency": 260.0, "duration_ms": 12.0, "shape": "triangle"}}},
}


def shape(name: str, ph: np.ndarray) -> np.ndarray:
    """emphasis_oscillator.c haptic_renderer_emphasis_shape_process (ph 0..1)."""
    if name == "saw":
        return 1.0 - 2.0 * ph
    if name == "sine":
        return np.sin(2 * np.pi * ph)
    if name == "square":
        return np.where(ph < 0.5, 1.0, -1.0)
    if name == "triangle":
        return 1.0 - np.abs(2.0 - np.abs(3.0 - 4.0 * ph))
    raise ValueError(name)


def load(src) -> dict:
    """.haptic v1 (path or parsed dict) -> {"amp": [(t, a)], "freq": [(t, f)], "emph": [(t, a, f)], "length": s}."""
    d = src if isinstance(src, dict) else json.loads(Path(src).read_text())
    if d.get("version", {}).get("major") != 1:
        raise ValueError(f".haptic version {d.get('version')} not supported (1.x only)")
    env = d["signals"]["continuous"]["envelopes"]
    amp = [(float(b["time"]), float(b["amplitude"])) for b in env["amplitude"]]
    emph = [(float(b["time"]), float(b["emphasis"]["amplitude"]), float(b["emphasis"]["frequency"]))
            for b in env["amplitude"] if b.get("emphasis")]
    freq = [(float(b["time"]), float(b["frequency"])) for b in env.get("frequency") or []]
    return {"amp": amp, "freq": freq, "emph": emph, "length": amp[-1][0] if amp else 0.0}


def render(clip: dict, sr: int, acf: dict, amp_scale: float = 1.0, freq_shift: float = 0.0) -> np.ndarray:
    """Whole clip, mono, at sr (synthesis mode of Meta's renderer)."""
    c, e = acf["continuous"], acf["emphasis"]
    n = max(1, int(np.floor(clip["length"] * sr)))
    t = np.arange(n) / sr
    a_t, a_v = zip(*clip["amp"])
    amp = np.clip(np.interp(t, a_t, a_v) * amp_scale, 0.0, 1.0) * c["gain"]
    if clip["freq"]:
        f_t, f_v = zip(*clip["freq"])
        fq = np.interp(t, f_t, f_v)
    else:
        fq = np.full(n, 0.5)  # continuous_oscillator.c reset: start in the middle of the range
    fq = np.clip(fq + freq_shift, 0.0, 1.0)
    hz = c["frequency_min"] + fq * (c["frequency_max"] - c["frequency_min"])
    ph = np.cumsum(hz / sr)
    cont_duck = np.ones(n)
    burst = np.zeros(n)
    fmin, fmax = e["frequency_min"], e["frequency_max"]
    g0 = e["gain"]
    g1 = e["gain"] * (1.0 - e["fade_out_percent"] / 100.0)
    starts = [int(round(te * sr)) for te, _, _ in clip["emph"]] + [n]
    for k, (te, ea, ef) in enumerate(clip["emph"]):
        ea = min(1.0, max(0.0, ea * amp_scale))
        ef = min(1.0, max(0.0, ef + freq_shift))
        dur = (fmin["duration_ms"] + ef * (fmax["duration_ms"] - fmin["duration_ms"])) / 1000.0
        i0 = starts[k]
        i1 = min(i0 + int(dur * sr), starts[k + 1], n)  # the next emphasis restarts the oscillator
        if i1 <= i0:
            continue
        m = i1 - i0
        f = fmin["output_frequency"] + ef * (fmax["output_frequency"] - fmin["output_frequency"])
        p = (np.arange(m) * f / sr) % 1.0
        g = np.linspace(g0 * ea, g1 * ea, max(int(dur * sr), 1))[:m]
        burst[i0:i1] = ((1 - ef) * shape(fmin["shape"], p) + ef * shape(fmax["shape"], p)) * g
        cont_duck[i0:i1] = c["emphasis_ducking"]
    return amp * cont_duck * np.sin(2 * np.pi * ph) + burst


def resolve(name: str) -> Path:
    p = Path(name)
    return p if p.is_absolute() else HAPTIC_DIR / p

"""Effect generators + presets.

Preset JSON:
{
  "name": "...", "desc": "...",
  "layers": [
    {"gen": "grains", "p": {...}, "pos": {"x": 0, "y": 0.8} | [[t,x,y],...],
     "loop": false, "gain_db": -6, "start": 0, "dur": null, "env": {"a":..,"r":..}, "spread": 0},
    {"voice": "click", "at": [0.0] | "rate": 8, "pos": {...}, "gain_db": 0}
  ]
}
Param values: number or ["drive", lo, hi] (live "drive" slider 0..1 = game state:
rain intensity, RPM, charge, ...) or ["curve", [[t, v], ...]] (linear in layer time, held at the ends; evaluated
per block = 10 ms).
Layer "env": {"a","d","s","r","shape": "lin"|"cos"}. Layer "duck": {"by": <1-based layer>, "depth_db", "attack_ms",
"release_ms", "ref_db"}: this layer is pushed down while layer "by" plays (sidechain). Preset "priority" (int, default
0) + "duck_others": {same keys, "ref_db" absolute dBFS}: while this effect plays, effects with lower priority are
ducked per actuator (engine). Preset "review": false hides test/superseded presets from the review list.
Direction (bridge, external sources): EffectInst.pan -1..1 = left/right balance on top of the layers' own positions
(grains and firmware voices too); preset "directional": "sweep" (+ "sweep_from": "left"|"right", default left) instead
mirrors the layers' x when the source is on the other side and centres x for sources ahead/behind.
Preset "floor": true | {"lp_near", "lp_far", "attack_far_ms"}: structure-borne source (stomp, quake): grips only,
and with distance (bridge gain 1 -> 0.15) a low-pass closes and the attack softens, on top of the gain.
Position and layer gain changes ramp linearly over each 10 ms block (no zipper steps).
"""
from __future__ import annotations

import json
import math
from pathlib import Path as FsPath

import numpy as np

from . import dsp
from .sc2026 import ACTUATORS, GL, GR, GRIPS, PADS, PL, PR
from .spatial import Path, gains

SR = 8000  # internal render rate (grips native). Pads = decimated ×2.
PRESET_DIR = FsPath(__file__).parent / "presets"


def val(v, drive: float, t: float = 0.0):
    if isinstance(v, list) and len(v) == 3 and v[0] == "drive":
        return v[1] + (v[2] - v[1]) * drive
    if isinstance(v, list) and len(v) == 2 and v[0] == "curve":  # time automation [own idea, review 2026-11-18]
        pts = v[1]
        return float(np.interp(t, [p[0] for p in pts], [p[1] for p in pts]))
    return v


# --- generators (mono @ 8 kHz, stateful, block based) ---------------------------
class Gen:
    per_grain_position = False
    t_now = 0.0  # layer time of the current block (set by EffectInst.render), for "curve" params

    def __init__(self, p: dict, rng: np.random.Generator):
        self.p, self.rng = p, rng

    def P(self, k, drive, default=None):
        return val(self.p.get(k, default), drive, self.t_now)

    def render(self, t0: float, n: int, drive: float) -> np.ndarray:
        raise NotImplementedError

    def _am(self, y, n, drive):
        """Optional AM, p: am_hz, am_depth, am_phase (0..1 of the AM period). Shared by Tone and Sweep."""
        am, depth = self.P("am_hz", drive, 0), self.P("am_depth", drive, 0)
        if am and depth:
            if not hasattr(self, "amph"):  # layer shift (review 2026-11-18)
                self.amph = 2 * np.pi * float(val(self.p.get("am_phase", 0.0), 0.0))
            aph = self.amph + 2 * np.pi * am / SR * np.arange(1, n + 1)
            self.amph = float(aph[-1] % (2 * np.pi))
            y *= 1 - depth * 0.5 * (1 + np.sin(aph))
        return y


class Tone(Gen):
    """Sine (or saw) with optional AM. p: freq, phase (0..1 cycle, start offset), am_hz, am_depth,
    am_phase (0..1 of the AM period, start offset), wave, wander (0..1), wander_hz."""

    def __init__(self, p, rng):
        super().__init__(p, rng)
        self.ph = 2 * np.pi * float(val(p.get("phase", 0.0), 0.0))  # carrier shift (GUI tuning, 2026-11-18)

    def render(self, t0, n, drive):
        f = self.P("freq", drive, 170)
        ph = self.ph + 2 * np.pi * f / SR * np.arange(1, n + 1)
        self.ph = float(ph[-1] % (2 * np.pi))
        if self.p.get("wave") == "saw":
            y = 2 * ((ph / (2 * np.pi)) % 1.0) - 1
        else:
            y = np.sin(ph)
        y = self._am(y, n, drive)
        wd = self.P("wander", drive, 0)
        if wd:  # slow, non-repeating intensity drift: two incommensurate sines [own idea, review 2026-11-18]
            w = self.P("wander_hz", drive, 0.4)
            tt = t0 + np.arange(n) / SR
            if not hasattr(self, "wph"):
                self.wph = self.rng.uniform(0, 2 * np.pi, 2)
            m = 0.5 * (np.sin(2 * np.pi * w * 0.73 * tt + self.wph[0]) + np.sin(2 * np.pi * w * 1.19 * tt + self.wph[1]))
            y *= 1 - wd * 0.5 * (1 + m)
        return y


class Noise(Gen):
    """Band-limited noise. p: lp, hp (Hz; both may be drive/curve values -> swept band).
    4th-order Butterworth LP + 2nd-order HP (scipy, as in eq.py). Was one-pole (6 dB/oct): lp 60 Hz was only
    ~24 dB down at 1 kHz -> audible hiss (user review 2026-11-18, research/VIBRATION_SOURCES.md §6).
    Gain x3 kept: Butterworth band power ~1.03*lp ~= old one-pole power below 2*lp (1.1*lp), so the felt level
    stays, only the leak above goes [own derivation]."""

    def __init__(self, p, rng):
        super().__init__(p, rng)
        self.lp_f, self.hp_f, self.sos, self.zi = None, None, None, None

    def _design(self, lp, hp):
        lp = float(min(max(round(lp / 5) * 5, 10), 0.45 * SR))
        hp = float(round(hp / 5) * 5) if hp else 0.0
        if (lp, hp) == (self.lp_f, self.hp_f):
            return
        from scipy.signal import butter
        secs = [butter(4, lp, "low", fs=SR, output="sos")]
        if hp > 0:
            secs.append(butter(2, hp, "high", fs=SR, output="sos"))
        sos = np.vstack(secs)
        if self.zi is None or self.zi.shape[0] != sos.shape[0]:
            self.zi = np.zeros((sos.shape[0], 2))
        self.sos, self.lp_f, self.hp_f = sos, lp, hp  # state carried across changes (5 Hz steps)

    def render(self, t0, n, drive):
        from scipy.signal import sosfilt
        self._design(self.P("lp", drive, 300), self.P("hp", drive, 20))
        x, self.zi = sosfilt(self.sos, self.rng.standard_normal(n), zi=self.zi)
        return x * 3.0


class Grains(Gen):
    """Poisson grains: short bursts at freq, random gain + position (rain, gravel).
    p: rate (/s), freq, cycles, gain_min, gain_max (dB), x [lo,hi], y [lo,hi], decay."""

    per_grain_position = True

    def __init__(self, p, rng):
        super().__init__(p, rng)
        self.active: list = []  # [wave, idx, gains]

    def _grain(self, drive):
        f = self.P("freq", drive, 250) * self.rng.uniform(0.85, 1.15)
        cyc = self.P("cycles", drive, 2)
        m = max(2, int(SR * cyc / f))
        t = np.arange(m) / SR
        w = np.sin(2 * np.pi * f * t) * np.exp(-t * f / max(cyc, 0.5) * self.P("decay", drive, 1.5))
        g = dsp.db(self.rng.uniform(self.P("gain_min", drive, -18), self.P("gain_max", drive, -4)))
        xr, yr = self.p.get("x", [-1, 1]), self.p.get("y", [0.6, 1.0])
        pos = gains(self.rng.uniform(*xr), self.rng.uniform(*yr))
        return [w * g, 0, pos]

    def render_multi(self, t0, n, drive) -> dict[str, np.ndarray]:
        out = {a: np.zeros(n) for a in ACTUATORS}
        rate = self.P("rate", drive, 10)
        k = self.rng.poisson(rate * n / SR)
        for _ in range(k):
            w, _, pos = self._grain(drive)
            self.active.append([w, 0, int(self.rng.integers(0, n)), pos])  # wave, idx, delay, gains
        self._mix_active(out, n)
        return out

    def _mix_active(self, out, n):
        """Mix running grains [wave, idx, delay-in-block, gains] into out (shared with Hits)."""
        keep = []
        for g in self.active:
            w, idx, delay, pos = g
            m = min(n - delay, len(w) - idx)
            if m > 0:
                seg = w[idx:idx + m]
                for a in ACTUATORS:
                    out[a][delay:delay + m] += seg * pos[a]
                g[1] = idx + m
            g[2] = 0
            if g[1] < len(w):
                keep.append(g)
        self.active = keep


class Hits(Grains):
    """Impact hits: exponential pitch drop per hit, noise click that decays 3x faster than the body, optional
    inharmonic partial (own height: e.g. body on the grips, partial on the pads), optional doublet (lub-dub),
    one-shots ("at") or a rhythm ("rate" with jitter).
    p: freq, f_end (Hz, exp glide over dur), dur, attack, decay (s, 1/e time constant), noise (0..1 share),
    noise_lp (Hz, default min(3*freq, 250)), partial (ratio, 0 = off), partial_gain (0.25), partial_attack (s, raised cosine, 0.008), partial_y (height of the
    partial; null = mixed into the hit), at [s...] | rate (/s, drive/curve ok) + jitter (0..1 of the period),
    doublet_s (0 = off), doublet_gain (0.7), gain_jitter [lo, hi] dB ([-1.4, 0]), x (number | [lo, hi]), y.
    Grain formulas (glide f*exp(kt), env min(1,t/a)*exp(-t/decay), 2 ms tail, noise LP + 3x decay, partial 1.6x
    decay, doublet +0.18 s x0.7, jitter (r-0.5)*j/rate, amp 0.85..1) ported from Jellybit/DualSense-Haptic-Designer
    (MIT, Copyright (c) 2026 Jellybit), src/renderer/src/haptics/dsp.ts GrainVoice + designer/clips/model.ts
    renderClip/CLIP_PRESETS, read 2026-11-18. Partial on a separate actuator height = own idea."""

    def __init__(self, p, rng):
        super().__init__(p, rng)
        self.pending = sorted((float(t), 0.0) for t in p.get("at", []))  # (layer time, extra gain dB)
        self.next_t = 0.0 if p.get("rate") else None

    def _hit(self, drive, gdb):
        P = lambda k, d: self.P(k, drive, d)
        f0 = P("freq", 110)
        f1, dur = P("f_end", f0), P("dur", 0.12)
        m = max(2, int(SR * dur))
        t = np.arange(m) / SR
        k = math.log(max(f1, 1) / max(f0, 1)) / dur
        ph = 2 * np.pi * np.cumsum(f0 * np.exp(k * t)) / SR
        dec = max(P("decay", 0.035), 1e-4)
        env = np.minimum(1, t / max(P("attack", 0.002), 1e-4)) * np.exp(-t / dec)
        env *= np.minimum(1, (dur - t) / 0.002)
        body = np.sin(ph)
        nz = P("noise", 0)
        if nz:
            from scipy.signal import butter, sosfilt
            lp = min(P("noise_lp", min(3 * f0, 250)), 0.45 * SR)
            click = sosfilt(butter(2, lp, "low", fs=SR, output="sos"), self.rng.uniform(-1, 1, m)) * np.exp(-3 * t / dec)
            body = body * (1 - nz) + click * nz * 2
        g = dsp.db(gdb + self.rng.uniform(*self.p.get("gain_jitter", [-1.4, 0])))
        xr = self.p.get("x", 0)
        x = self.rng.uniform(*xr) if isinstance(xr, list) else xr
        y = self.p.get("y", 0)
        waves = []
        pr, pg, py = P("partial", 0), P("partial_gain", 0.25), self.p.get("partial_y")
        if pr:
            pa = max(P("partial_attack", 0.008), 1e-4)  # softer onset: a 2 ms start splatters >300 Hz on the pads
            part = np.sin(ph * pr) * np.exp(-t * 1.6 / dec) * pg * (0.5 - 0.5 * np.cos(np.pi * np.minimum(1, t / pa)))
            part /= np.maximum(np.minimum(1, t / max(P("attack", 0.002), 1e-4)), 1e-6)  # env's attack applied once
            if py is None:
                body = body * (1 - pg) + part
            else:
                waves.append((part * env * g, gains(x, py)))
        waves.append((body * env * g, gains(x, y)))
        return waves

    def render_multi(self, t0, n, drive):
        out = {a: np.zeros(n) for a in ACTUATORS}
        t1 = t0 + n / SR
        rate = self.P("rate", drive, 0)
        while rate and self.next_t is not None and self.next_t < t1:
            self.pending.append((self.next_t, 0.0))
            jit = self.P("jitter", drive, 0)
            self.next_t += (1 + (self.rng.uniform() - 0.5) * jit) / rate
        self.pending.sort()
        keep = []
        for th, gdb in self.pending:
            if th >= t1:
                keep.append((th, gdb))
                continue
            for w, pos in self._hit(drive, gdb):
                self.active.append([w, 0, int(min(max(th - t0, 0) * SR, n - 1)), pos])
            ds = self.P("doublet_s", drive, 0)
            if ds and gdb == 0.0:
                keep.append((th + ds, 20 * math.log10(max(self.P("doublet_gain", drive, 0.7), 1e-3))))
        self.pending = keep
        self._mix_active(out, n)
        return out


class Swell(Gen):
    """Low body that rises + decays (thunder, explosion body). Shaped by layer env.
    p: freq, noise (0..1 mix), rough (AM depth)."""

    def __init__(self, p, rng):
        super().__init__(p, rng)
        self.tone = Tone({"freq": p.get("freq", 45), "phase": p.get("phase", 0.0)}, rng)
        self.noise = Noise({"lp": p.get("lp", 120)}, rng)

    def render(self, t0, n, drive):
        mix = self.P("noise", drive, 0.4)
        return (1 - mix) * self.tone.render(t0, n, drive) + mix * self.noise.render(t0, n, drive)


class Engine(Gen):
    """Harmonic stack at firing freq + load roughness. p: rpm, cylinders, harmonics, rough."""

    def __init__(self, p, rng):
        super().__init__(p, rng)
        self.ph = 0.0
        self.noise = Noise({"lp": 200}, rng)

    def render(self, t0, n, drive):
        rpm, cyl = self.P("rpm", drive, 2000), self.P("cylinders", drive, 4)
        f0 = rpm / 60 * cyl / 2
        ph = self.ph + 2 * np.pi * f0 / SR * np.arange(1, n + 1)
        self.ph = float(ph[-1] % (2 * np.pi))
        y = np.zeros(n)
        for h in range(1, int(self.P("harmonics", drive, 4)) + 1):
            y += np.sin(h * ph) / h
        return 0.6 * y + self.P("rough", drive, 0.2) * self.noise.render(t0, n, drive)


class Pulses(Gen):
    """Pulse train on a carrier (shock, machinery). p: on_ms, off_ms, jitter, freq, ramp_ms (edge, 0 = hard)."""

    def __init__(self, p, rng):
        super().__init__(p, rng)
        self.tone = Tone({"freq": p.get("freq", 250), "phase": p.get("phase", 0.0)}, rng)
        self.phase_ms = 0.0
        self.cur_off = None

    def render(self, t0, n, drive):
        on, off = self.P("on_ms", drive, 4), self.P("off_ms", drive, 25)
        jit = self.P("jitter", drive, 0.3)
        ramp = self.P("ramp_ms", drive, 0)
        gate = np.zeros(n)
        dt = 1000 / SR
        for i in range(n):
            if self.cur_off is None:
                self.cur_off = off * (1 + self.rng.uniform(-jit, jit))
            if self.phase_ms < on:
                if ramp:  # raised-cosine edges: hard gating = clicks = audible splatter (review 2026-11-18)
                    r = min(self.phase_ms, on - self.phase_ms) / ramp
                    gate[i] = 0.5 - 0.5 * math.cos(math.pi * min(r, 1.0))
                else:
                    gate[i] = 1
            self.phase_ms += dt
            if self.phase_ms >= on + self.cur_off:
                self.phase_ms, self.cur_off = 0.0, None
        return gate * self.tone.render(t0, n, drive)


class Sweep(Gen):
    """Exponential sweep f0 → f1 over dur s (charge-up, whoosh). p: f0, f1, dur, phase, am_hz/am_depth/am_phase
    (flutter, as in the reference whooshes, VIBRATION_SOURCES.md §8)."""

    def __init__(self, p, rng):
        super().__init__(p, rng)
        self.ph = 2 * np.pi * float(val(p.get("phase", 0.0), 0.0))

    def render(self, t0, n, drive):
        f0, f1, d = self.P("f0", drive, 60), self.P("f1", drive, 300), self.P("dur", drive, 1.0)
        t = t0 + np.arange(n) / SR
        f = f0 * (f1 / f0) ** np.clip(t / d, 0, 1)
        ph = self.ph + np.cumsum(2 * np.pi * f / SR)
        self.ph = float(ph[-1] % (2 * np.pi))
        return self._am(np.sin(ph), n, drive)


class Haptic(Gen):
    """Meta `.haptic` clip (Meta Haptics Studio). p: file | clip (parsed dict), acf ("grip" | "pad" | dict),
    amp_scale, freq_shift. Rendering ported from facebook/meta-haptics-sdk (MIT): workstation/haptic_clip.py."""

    def __init__(self, p, rng):
        super().__init__(p, rng)
        from . import haptic_clip as hc
        acf = p.get("acf", "grip")
        clip = hc.load(p["clip"] if "clip" in p else hc.resolve(p["file"]))
        self.y = hc.render(clip, SR, hc.ACF[acf] if isinstance(acf, str) else acf,
                           float(p.get("amp_scale", 1.0)), float(p.get("freq_shift", 0.0)))
        self.length = clip["length"]

    def render(self, t0, n, drive):
        i = int(round(t0 * SR))
        out = np.zeros(n)
        seg = self.y[max(i, 0):max(i + n, 0)]
        out[:len(seg)] = seg
        return out


GENS = {"tone": Tone, "noise": Noise, "grains": Grains, "swell": Swell,
        "engine": Engine, "pulses": Pulses, "sweep": Sweep, "hits": Hits, "haptic": Haptic}
VOICES = ("click", "strong", "pulse", "tone", "sweep")


# --- layer / effect instances ---------------------------------------------------
SWEEP_CENTRE = 0.3  # |pan| below this = source ahead/behind -> sweep presets play centred (no L/R motion)


def balance(pan: float, law: str = "equal_power") -> tuple[float, float]:
    """(left, right) gains for pan -1..1, 1/1 at the centre.
    equal_power: sqrt(2)*cos/sin of (pan+1)*pi/4 (constant-power pan law; loud side up to +3 dB);
    constant_sum: near side stays at 1, far side fades linearly (no boost)."""
    p = max(-1.0, min(1.0, float(pan)))
    if law == "constant_sum":
        return min(1.0, 1.0 - p), min(1.0, 1.0 + p)
    th = (p + 1) * math.pi / 4
    return math.sqrt(2) * math.cos(th), math.sqrt(2) * math.sin(th)

def _ramp(prev, cur, n):
    """Linear ramp prev -> cur over one block (scalar when unchanged). Stops 10 ms zipper steps when a path moves,
    a GUI slider/mute changes a layer gain. Idea: 10 ms parameter smoothing in Jellybit/DualSense-Haptic-Designer
    (MIT) dsp.ts ContinuousVoice (one-pole there; linear per block here, own choice)."""
    if prev is None or prev == cur:
        return cur
    return prev + (cur - prev) * np.arange(1, n + 1) / n


def env_gain(t: np.ndarray, env: dict, dur, released_at) -> np.ndarray:
    """ADSR. shape "cos": raised-cosine attack/release instead of linear ramps (no slope corners at start/end;
    review 2026-11-18 "buzz, needs fade-in/out") [own idea]."""
    a, d, s, r = env.get("a", 0.005), env.get("d", 0.0), env.get("s", 1.0), env.get("r", 0.05)
    cos = env.get("shape") == "cos"
    ramp = np.clip(t / max(a, 1e-6), 0, 1)
    g = np.where(t < a, 0.5 - 0.5 * np.cos(np.pi * ramp) if cos else ramp, 1.0)
    if d > 0:
        g = np.where(t >= a, s + (1 - s) * np.exp(-(t - a) / d), g)
    end = dur if dur is not None else released_at
    if end is not None:
        k = np.clip(1 - (t - end) / max(r, 1e-6), 0, 1)
        g = g * (0.5 - 0.5 * np.cos(np.pi * k) if cos else k)
    return np.clip(g, 0, None)


class Ducker:
    """Sidechain ducking gain from a key level (0..1 after /ref). Smoothed branching peak detector after
    Giannoulis, Massberg & Reiss, "Digital Dynamic Range Compressor Design - A Tutorial and Analysis",
    JAES 60(6), 2012 (eq. 17), evaluated once per block; gain ramped linearly across the block (no zipper).
    Use as priority mix / ducking like game-audio HDR mixing (DICE Frostbite, Wwise HDR; see
    research/VIBRATION_SOURCES.md §8). Gain law (linear in amplitude, floor = depth_db) [own choice]."""

    def __init__(self, spec: dict, ref: float, block_s: float):
        self.floor = dsp.db(spec.get("depth_db", -9))
        self.aa = math.exp(-block_s / max(spec.get("attack_ms", 10) / 1000, 1e-4))
        self.ar = math.exp(-block_s / max(spec.get("release_ms", 250) / 1000, 1e-4))
        self.ref, self.y, self.g = max(ref, 1e-6), 0.0, 1.0

    def step(self, key_peak: float, n: int) -> np.ndarray:
        x = min(key_peak / self.ref, 1.0)
        c = self.aa if x > self.y else self.ar
        self.y = c * self.y + (1 - c) * x
        g_new = 1 - (1 - self.floor) * self.y
        ramp = self.g + (g_new - self.g) * (np.arange(1, n + 1) / n)
        self.g = g_new
        return ramp

    @property
    def idle(self):
        return self.y < 1e-3


class LayerInst:
    def __init__(self, spec: dict, rng):
        self.spec = spec
        self.start = spec.get("start", 0.0)
        self.dur = spec.get("dur")
        self.env = spec.get("env", {})
        self.gain = dsp.db(spec.get("gain_db", 0))
        self.spread = spec.get("spread", 0.0)
        self.path = Path(spec.get("pos", {"x": 0, "y": 0.5}), spec.get("loop", False))
        self.voice = spec.get("voice")
        self.gen = None if self.voice else GENS[spec["gen"]](spec.get("p", {}), rng)
        if self.dur is None and getattr(self.gen, "length", None):  # clip-based generators end with the clip
            self.dur = self.gen.length
        self.voice_times = list(spec.get("at", [])) if self.voice else []
        self.rng = rng
        self.duck = spec.get("duck")  # {"by": 1-based layer, ...}; resolved in EffectInst
        self.ducker = None
        self.g_prev, self.gain_prev = None, None  # last block's position gains / layer gain (ramps)

    def done(self, t, released_at) -> bool:
        r = self.env.get("r", 0.05)
        end = self.start + self.dur if self.dur is not None else (released_at)
        return end is not None and t > end + r + 0.05


class EffectInst:
    """A playing effect. render() → per-actuator blocks + due voice commands."""

    def __init__(self, preset: dict, seed=None, pos_override=None, gain: float = 1.0):
        self.preset = preset
        self.gain = gain  # per-play scale (e.g. distance attenuation from a game bridge)
        self.rng = np.random.default_rng(seed)
        self.layers = [LayerInst(l, self.rng) for l in preset["layers"]]
        for i, L in enumerate(self.layers):  # in-effect sidechain: key must be another synthesized layer
            k = (L.duck or {}).get("by", 0) - 1
            if L.duck and 0 <= k < len(self.layers) and k != i and not self.layers[k].voice:
                key = self.layers[k]
                L.duck_key = k
                L.ducker = Ducker(L.duck, key.gain * dsp.db(L.duck.get("ref_db", -6)), 80 / SR)
        self.pan, self.pan_law, self.y_override = None, "equal_power", None  # set by the bridge
        self.drive = None  # per-effect game state 0..1 (bridge: rain / wind from hook K); None = engine drive
        self.directional = preset.get("directional")
        fl = preset.get("floor")
        self.floor = ({} if fl is True else dict(fl)) if fl else None
        self.floor_zi = None
        self.sweep_from = preset.get("sweep_from", "left")
        self.priority = preset.get("priority", 0)
        self.duck_others = preset.get("duck_others")
        self.layer_rec = None  # [ {act: [blocks]} ] per layer when capture() was called (audit)
        self.t = 0.0
        self.released_at = None
        self.pos_override = pos_override  # (x, y) from GUI puck

    def capture(self):
        self.layer_rec = [{a: [] for a in ACTUATORS} for _ in self.layers]

    def release(self):
        if self.released_at is None:
            self.released_at = self.t

    @property
    def finished(self):
        return all(l.done(self.t, self.released_at) for l in self.layers)

    def render(self, n: int, drive: float, spatial: bool = True):
        out = {a: np.zeros(n) for a in ACTUATORS}
        voices = []  # (time_offset_s, kind, gains, gain_db, spec)
        t0 = self.t
        tt = t0 + np.arange(n) / SR
        parts, peaks = [None] * len(self.layers), [0.0] * len(self.layers)
        for i, L in enumerate(self.layers):
            lt = tt - L.start
            if lt[-1] < 0:
                continue
            rel = None if self.released_at is None else self.released_at - L.start
            if L.done(lt[0], rel):
                continue
            x, y = self.pos_override or L.path.at(max(lt[0], 0))
            if not self.pos_override:
                if self.y_override is not None:  # bridge_map "y" column (height only)
                    y = self.y_override
                if self.floor is not None:
                    y = 0.0  # structure-borne: through the grips (hands on the "wall")
                if self.pan is not None and self.directional == "sweep":
                    if abs(self.pan) < SWEEP_CENTRE:
                        x = 0.0
                    elif (self.pan > 0) == (self.sweep_from == "left"):
                        x = -x  # source on the other side: mirror the sweep
            g = gains(x, y, L.spread) if spatial else {a: 0.5 for a in ACTUATORS}
            if L.voice:
                voices += self._due_voices(L, lt, n, drive, g)
                continue
            e = env_gain(np.maximum(lt, 0), L.env, L.dur, rel) * (lt >= 0)
            L.gen.t_now = max(lt[0], 0)
            if L.gen.per_grain_position:
                multi = L.gen.render_multi(max(lt[0], 0), n, drive)
                if not spatial:  # collapse to equal distribution
                    s = sum(multi.values()) * 0.5
                    multi = {a: s for a in ACTUATORS}
                gr = _ramp(L.gain_prev, L.gain, n)
                parts[i] = {a: multi[a] * e * gr for a in ACTUATORS}
                peaks[i] = max(float(np.max(np.abs(v))) for v in parts[i].values())
            else:
                mono = L.gen.render(max(lt[0], 0), n, drive) * e * _ramp(L.gain_prev, L.gain, n)
                gp = L.g_prev or g
                parts[i] = {a: mono * _ramp(gp[a], g[a], n) for a in ACTUATORS}
                L.g_prev = g
                peaks[i] = float(np.max(np.abs(mono)))
            L.gain_prev = L.gain
        for i, L in enumerate(self.layers):  # sidechain after all keys are rendered (key = pre-duck level)
            if L.ducker is not None:
                dg = L.ducker.step(peaks[L.duck_key], n)
                if parts[i] is not None:
                    parts[i] = {a: v * dg for a, v in parts[i].items()}
            if parts[i] is not None:
                for a in ACTUATORS:
                    out[a] += parts[i][a]
            if self.layer_rec is not None:
                for a in ACTUATORS:
                    self.layer_rec[i][a].append(parts[i][a] * self.gain if parts[i] is not None else np.zeros(n))
        if self.floor is not None:
            self._floor(out, t0, n)
        self.t += n / SR
        if self.pan is not None and self.directional != "sweep" and spatial:
            wl, wr = balance(self.pan, self.pan_law)
            w = {GL: wl, PL: wl, GR: wr, PR: wr}
            for a in ACTUATORS:
                out[a] *= w[a]
            voices = [(t, k, {a: v * w[a] for a, v in g.items()}, db_, sp) for t, k, g, db_, sp in voices]
        if self.gain != 1.0:
            for a in ACTUATORS:
                out[a] *= self.gain
            gdb = 20 * math.log10(max(self.gain, 1e-6))
            voices = [(t, k, g, db_ + gdb, sp) for t, k, g, db_, sp in voices]
        return out, voices

    def _floor(self, out, t0, n):
        """Distance for structure-borne sources [own idea, user 2026-11-18: floor shakes, felt through a wall]:
        high frequencies die faster along a floor, so far = duller and softer onset. near = bridge gain mapped
        0.15..1 -> 0..1 (gain 1 = GUI / near). lp_near 250 Hz (grip top: no change), lp_far 70 Hz,
        attack_far_ms 40 (linear fade-in from the effect start). Gait dataset (Chakraborty et al. 2025, Sci Data
        12:1617): footstep floor vibration mostly 0-250 Hz."""
        from scipy.signal import butter, sosfilt
        near = min(1.0, max(0.0, (self.gain - 0.15) / 0.85))
        f = self.floor
        if near < 1.0:
            fc = f.get("lp_far", 70.0) + (f.get("lp_near", 250.0) - f.get("lp_far", 70.0)) * near
            sos = butter(2, fc, "low", fs=SR, output="sos")
            if self.floor_zi is None:
                self.floor_zi = {a: np.zeros((sos.shape[0], 2)) for a in ACTUATORS}
            for a in ACTUATORS:
                out[a], self.floor_zi[a] = sosfilt(sos, out[a], zi=self.floor_zi[a])
        att = f.get("attack_far_ms", 40.0) / 1000 * (1 - near)
        if att > 0 and t0 < att:
            r = np.minimum(1, (t0 + np.arange(n) / SR) / att)
            for a in ACTUATORS:
                out[a] *= r

    def _due_voices(self, L, lt, n, drive, g):
        res = []
        t_a, t_b = lt[0], lt[0] + n / SR
        for vt in L.voice_times:
            if t_a <= vt < t_b:
                res.append((vt - t_a, L.voice, g, L.spec.get("gain_db", 0), L.spec))
        rate = val(L.spec.get("rate", 0), drive)
        stop = L.dur if L.dur is not None else (None if self.released_at is None else self.released_at - L.start)
        if rate and t_a >= 0 and (stop is None or t_a < stop):
            for _ in range(self.rng.poisson(rate * n / SR)):
                gg = g
                if "x" in L.spec or "y" in L.spec:
                    xr, yr = L.spec.get("x", [-1, 1]), L.spec.get("y", [0.6, 1])
                    gg = gains(self.rng.uniform(*xr), self.rng.uniform(*yr))
                db_ = L.spec.get("gain_db", 0) + self.rng.uniform(*L.spec.get("gain_jitter", [0, 0]))
                res.append((self.rng.uniform(0, n / SR), L.voice, gg, db_, L.spec))
        return res


def load_presets(d: FsPath = PRESET_DIR) -> dict[str, dict]:
    out = {}
    for f in sorted(d.glob("*.json")):
        p = json.loads(f.read_text())
        p.setdefault("name", f.stem)
        out[f.stem] = p
    return out


def decimate_pad(x: np.ndarray, factor: int) -> np.ndarray:
    """8 kHz → 8k/factor with box average (pads ≤ 4 kHz)."""
    m = len(x) // factor * factor
    return x[:m].reshape(-1, factor).mean(axis=1)


__all__ = ["EffectInst", "load_presets", "GENS", "VOICES", "SR", "GRIPS", "PADS", "decimate_pad"]

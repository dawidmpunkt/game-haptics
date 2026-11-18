"""Per-actuator EQ from LDV measurements + pad clock resampler.

Curves: measurements/ldv/eq_curves.json (analysis/ldv_eq.py). Cut-only, flat velocity.
EQ depth 0..1 scales the curve (flat velocity ≠ flat feel; 100 % kills the grip rumble band).
Makeup gain = level match for A/B (own idea): -mean(applied EQ dB) over the actuator's flat band.

Peaking biquad: formulas from the RBJ "Audio EQ Cookbook" (R. Bristow-Johnson). Formulas only.
Greedy PEQ fitting: idea from AutoEq (github.com/jaakkopasanen/AutoEq, MIT). No code used.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfilt

from .sc2026 import GL, GR, PL, PR

JSON = Path(__file__).resolve().parent.parent / "measurements" / "ldv" / "eq_curves.json"
KEY = {GL: "sc2_grip", GR: "sc2_grip", PL: "sc2_pad", PR: "sc2_pad"}


# ---------- peaking biquad ----------

def peaking(f0: float, gain_db: float, q: float, fs: float) -> np.ndarray:
    """RBJ peaking EQ → one SOS row [b0 b1 b2 1 a1 a2]."""
    A = 10 ** (gain_db / 40)
    w = 2 * np.pi * f0 / fs
    al = np.sin(w) / (2 * q)
    c = np.cos(w)
    b = np.array([1 + al * A, -2 * c, 1 - al * A])
    a = np.array([1 + al / A, -2 * c, 1 - al / A])
    return np.concatenate([b / a[0], a / a[0]])


def sos_db(sos: np.ndarray, f: np.ndarray, fs: float) -> np.ndarray:
    z = np.exp(-1j * 2 * np.pi * f / fs)
    h = np.ones_like(z)
    for b0, b1, b2, _, a1, a2 in np.atleast_2d(sos):
        h *= (b0 + b1 * z + b2 * z * z) / (1 + a1 * z + a2 * z * z)
    return 20 * np.log10(np.abs(h))


def fit_peq(f, target, fs, n_max=8, tol=1.0, passes=4):
    """Greedy: place a peak filter at the largest error, width from half-gain points,
    then refine all (f0, gain, Q) by coordinate search. Returns [(f0, g, q), ...]."""
    m = (f >= 20) & (f <= 0.45 * fs) & np.isfinite(target)
    f, t = np.asarray(f)[m], np.asarray(target)[m]
    lf = np.log2(f)
    filt: list[list[float]] = []

    def resp(fl):
        return sos_db(np.array([peaking(*p, fs) for p in fl]), f, fs) if fl else np.zeros_like(f)

    def cost(fl):
        e = t - resp(fl)
        return float(np.sqrt(np.mean(e * e)))

    for _ in range(n_max):
        err = t - resp(filt)
        i = int(np.argmax(np.abs(err)))
        g = float(err[i])
        if abs(g) < tol:
            break
        same = (np.sign(err) == np.sign(g)) & (np.abs(err) >= abs(g) / 2)
        lo = hi = i
        while lo > 0 and same[lo - 1]:
            lo -= 1
        while hi < len(f) - 1 and same[hi + 1]:
            hi += 1
        bw = max(lf[hi] - lf[lo], 1 / 6)
        q = float(np.clip(np.sqrt(2 ** bw) / (2 ** bw - 1), 0.4, 8))
        filt.append([float(f[i]), g, q])
        for _ in range(passes):
            for p in filt:
                for k, steps in ((0, (0.94, 1.06)), (1, (-0.5, 0.5)), (2, (0.8, 1.25))):
                    best = cost(filt)
                    for st in steps:
                        old = p[k]
                        p[k] = old * st if k != 1 else old + st
                        if k == 0:
                            p[k] = float(np.clip(p[k], 20, 0.45 * fs))
                        if k == 2:
                            p[k] = float(np.clip(p[k], 0.3, 10))
                        c = cost(filt)
                        if c < best:
                            best = c
                        else:
                            p[k] = old
    return [tuple(p) for p in filt]


# ---------- curves ----------

class Curves:
    def __init__(self, path: Path = JSON):
        self.ok = path.exists()
        self.js = json.load(open(path)) if self.ok else {}

    def _get(self, act, mode, level):
        e = self.js[KEY[act]][mode]
        L = e["levels"].get(str(level)) or e["levels"][min(e["levels"], key=lambda k: abs(int(k) - level))]
        f, eq = np.array(e["f_hz"], float), np.array([np.nan if v is None else v for v in L["eq_db"]], float)
        ok = np.isfinite(f) & np.isfinite(eq)
        return f[ok], eq[ok], L.get("flat_band_hz")

    def target(self, act, level=-12, depth=1.0, mode="pcm"):
        f, eq, band = self._get(act, mode, level)
        return f, depth * eq, band

    def makeup(self, act, level=-12, depth=1.0, mode="pcm") -> float:
        f, eq, band = self.target(act, level, depth, mode)
        if band:
            sel = (f >= band[0]) & (f <= band[1])
            return float(-np.mean(eq[sel]))
        return 0.0

    def fw_db(self, act, freq, level=-12, depth=1.0) -> float:
        """EQ + makeup gain for a firmware tone at freq (fw curve, played frequency)."""
        if not self.ok:
            return 0.0
        f, eq, _ = self.target(act, level, depth, "fw")
        g = float(np.interp(np.log(max(freq, 1)), np.log(f), eq))
        return g + self.makeup(act, level, depth)


class EqChain:
    """Stateful per-actuator PEQ (at the engine render rate) + makeup."""

    def __init__(self, curves: Curves, fs: float, level=-12, depth=0.5, grip_cap_hz=None, pad_low_cap_hz=None):
        self.fs, self.level, self.depth = fs, level, depth
        self.sos, self.zi, self.gain, self.peq = {}, {}, {}, {}
        for a in KEY:
            if not curves.ok or depth <= 0:
                self.sos[a] = None
                self.gain[a] = 1.0
                continue
            f, t, _ = curves.target(a, level, depth)
            if grip_cap_hz and a in (GL, GR):  # cap the boost above the grip band (review 2026-11-18: +2..9 dB >300 Hz)
                t = np.where(f > grip_cap_hz, np.minimum(t, np.interp(grip_cap_hz, f, t)), t)
            if pad_low_cap_hz and a in (PL, PR):  # mirror image for the pads, below their band (opt-in)
                t = np.where(f < pad_low_cap_hz, np.minimum(t, np.interp(pad_low_cap_hz, f, t)), t)
            peq = fit_peq(f, t, fs)
            self.peq[a] = peq
            self.sos[a] = np.array([peaking(*p, fs) for p in peq]) if peq else None
            self.zi[a] = np.zeros((len(peq), 2)) if peq else None
            self.gain[a] = 10 ** (curves.makeup(a, level, depth) / 20)

    def __call__(self, act, x):
        if self.sos.get(act) is None:
            return x * self.gain.get(act, 1.0)
        y, self.zi[act] = sosfilt(self.sos[act], x, zi=self.zi[act])
        return y * self.gain[act]


# ---------- pad resampler ----------

class FracResampler:
    """Stateful LP + linear-interp resampler fs_in → fs_out (non-integer ratio, e.g. 8000 → 3906.25)."""

    def __init__(self, fs_in: float, fs_out: float):
        self.step = fs_in / fs_out
        self.sos = butter(6, 0.45 * fs_out, fs=fs_in, output="sos")
        self.zi = np.zeros((self.sos.shape[0], 2))
        self.pos = 0.0   # next output position, in input samples rel. to current block start (≥ -1)
        self.prev = 0.0

    def __call__(self, x: np.ndarray) -> np.ndarray:
        y, self.zi = sosfilt(self.sos, x, zi=self.zi)
        n_in = len(y)
        if self.pos > n_in - 1:
            n = 0
        else:
            n = int(np.floor((n_in - 1 - self.pos) / self.step)) + 1
        p = self.pos + self.step * np.arange(n)
        buf = np.concatenate([[self.prev], y])
        out = np.interp(p + 1, np.arange(n_in + 1), buf)
        self.pos += self.step * n - n_in
        self.prev = float(y[-1]) if n_in else self.prev
        return out

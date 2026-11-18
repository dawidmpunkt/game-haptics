"""Small DSP helpers. µ-law per ITU-T G.711 (public spec, own implementation)."""
from __future__ import annotations

import numpy as np

_BIAS, _CLIP = 0x84, 32635


def ulaw_encode(x: np.ndarray) -> bytes:
    """float [-1, 1] → G.711 µ-law bytes (0xFF = +0, 0x80 = +max, 0x00 = -max)."""
    s = np.clip(np.round(np.asarray(x, dtype=np.float64) * 32767), -32768, 32767).astype(np.int32)
    sign = np.where(s < 0, 0x80, 0)
    mag = np.minimum(np.abs(s), _CLIP) + _BIAS
    exp = np.clip(np.floor(np.log2(mag)).astype(np.int32) - 7, 0, 7)
    mant = (mag >> (exp + 3)) & 0x0F
    return (~(sign | (exp << 4) | mant) & 0xFF).astype(np.uint8).tobytes()


def ulaw_decode(b: bytes) -> np.ndarray:
    u = ~np.frombuffer(b, dtype=np.uint8).astype(np.int32) & 0xFF
    sign, exp, mant = u & 0x80, (u >> 4) & 7, u & 0x0F
    mag = (((mant << 3) + _BIAS) << exp) - _BIAS
    return np.where(sign, -mag, mag).astype(np.float64) / 32767


def s16_encode(x: np.ndarray) -> bytes:
    return np.clip(np.round(np.asarray(x) * 32767), -32768, 32767).astype("<i2").tobytes()


def soft_clip(x: np.ndarray, drive: float = 1.0) -> np.ndarray:
    return np.tanh(x * drive) / np.tanh(drive) if drive > 0 else x


def knee_limit(x: np.ndarray, drive: float = 1.5, knee: float = 0.8) -> np.ndarray:
    """Limiter, linear below the knee: same small-signal gain as soft_clip (drive/tanh(drive), +4.4 dB at 1.5, so
    reviewed levels stay), straight up to output `knee`, tanh saturation towards 1.0 above (slope 1 at the knee).
    soft_clip bent every signal (review 2026-11-18: sword_swing_tone_soft raw -77 dB >300 Hz, -31 dB after it).
    [own design; soft-knee idea as in Giannoulis et al. 2012, VIBRATION_SOURCES.md §8]"""
    if drive <= 0:
        return x
    y = x * (drive / np.tanh(drive))
    a = np.abs(y)
    over = a > knee
    if over.any():
        y = y.copy()
        y[over] = np.sign(y[over]) * (knee + (1 - knee) * np.tanh((a[over] - knee) / (1 - knee)))
    return y


def db(v: float) -> float:
    return 10 ** (v / 20)


class OnePole:
    """Stateful one-pole low-pass (vectorised via lfilter-free cumulative trick is
    not exact, so simple loop; blocks are small)."""

    def __init__(self, fc: float, sr: float):
        self.a = float(np.exp(-2 * np.pi * fc / sr))
        self.z = 0.0

    def __call__(self, x: np.ndarray) -> np.ndarray:
        a, z = self.a, self.z
        y = np.empty_like(x)
        for i, v in enumerate(x):
            z = (1 - a) * v + a * z
            y[i] = z
        self.z = z
        return y


def biquad_bp(fc: float, q: float, sr: float):
    """RBJ band-pass (constant peak gain) coefficients."""
    w = 2 * np.pi * fc / sr
    al = np.sin(w) / (2 * q)
    b = np.array([al, 0, -al])
    a = np.array([1 + al, -2 * np.cos(w), 1 - al])
    return b / a[0], a / a[0]


class Biquad:
    def __init__(self, b, a):
        self.b, self.a = b, a
        self.z1 = self.z2 = 0.0

    def __call__(self, x: np.ndarray) -> np.ndarray:
        b0, b1, b2 = self.b
        _, a1, a2 = self.a
        z1, z2 = self.z1, self.z2
        y = np.empty_like(x)
        for i, v in enumerate(x):
            o = b0 * v + z1
            z1 = b1 * v - a1 * o + z2
            z2 = b2 * v - a2 * o
            y[i] = o
        self.z1, self.z2 = z1, z2
        return y

"""Position → per-actuator gains.

x: -1 left … +1 right.  y: 0 palm (grips) … 1 thumb (pads).
Energy-preserving (sum of squares = 1), like 4-speaker panning.
"""
from __future__ import annotations

import math

from .sc2026 import GL, GR, PL, PR


def gains(x: float, y: float, spread: float = 0.0) -> dict[str, float]:
    x = max(-1.0, min(1.0, x))
    y = max(0.0, min(1.0, y))
    ax = (x + 1) * math.pi / 4
    l, r = math.cos(ax), math.sin(ax)
    ay = y * math.pi / 2
    grip, pad = math.cos(ay), math.sin(ay)
    g = {GL: l * grip, GR: r * grip, PL: l * pad, PR: r * pad}
    if spread > 0:  # blend toward equal distribution
        eq = 0.5
        g = {k: math.sqrt((1 - spread) * v * v + spread * eq * eq) for k, v in g.items()}
    return g


class Path:
    """Keyframes [[t, x, y], ...] linearly interpolated. Static if one key."""

    def __init__(self, keys, loop: bool = False):
        if isinstance(keys, dict):
            keys = [[0.0, keys.get("x", 0.0), keys.get("y", 0.5)]]
        self.keys = sorted([list(map(float, k)) for k in keys])
        self.loop = loop
        self.length = self.keys[-1][0]

    def at(self, t: float) -> tuple[float, float]:
        k = self.keys
        if len(k) == 1:
            return k[0][1], k[0][2]
        if self.loop and self.length > 0:
            t %= self.length
        if t <= k[0][0]:
            return k[0][1], k[0][2]
        for a, b in zip(k, k[1:]):
            if t <= b[0]:
                f = (t - a[0]) / (b[0] - a[0]) if b[0] > a[0] else 1.0
                return a[1] + f * (b[1] - a[1]), a[2] + f * (b[2] - a[2])
        return k[-1][1], k[-1][2]

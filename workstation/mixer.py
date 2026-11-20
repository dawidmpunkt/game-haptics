"""Focus scheduler: which effects are felt when several play at once (WWHD focus mixer, phase 2 core).

Owner's design (2026-11-20, README "Ideas by the project owner" 5-7): at most N effects at once (start N = 2), a higher
priority cuts / suspends lower ones, suspended loops come back after a short pause ("whitespace") with a fade-in, a
hit on Link (prio "G") gates everything else and is followed by a short perceptual blackout.
Basis: touch fuses overlapping signals into one event (Kuroki et al. 2024), no tactile subitising (Gallace et al.
2006/2008), forward masking 100-200 ms (Gescheider), Meta haptic design guidelines 12/2023 (prioritise, avoid long
overlaps, whitespace, play in sync = no added delay). Mechanics (ranking, virtual voices, gain ramps) [own idea,
virtual voices as in game-audio middleware].

Effects carry `EffectInst.mix` = {"prio": G|P0|P1|P2, "type": static|loop|dynamic, "freq": showcase|high|med|low, ...}
(bridge: bridge_map.tsv mix columns). Effects without it (GUI / probe plays) bypass the scheduler and are always felt.
Ranking: prio, then rarer event frequency, then the newer effect.
- Top N: audible (gain 1). One that was suspended waits `whitespace_s` silent, then fades in over `fade_in_s`.
- Others: static -> cut (fade out over one block, released); loop / dynamic -> suspended (rendered silently).
- While a G effect plays everything else is muted (statics cut, loops suspended); after it ends `blackout_s` of
  silence for all others, then they fade back in.
"""
from __future__ import annotations

from dataclasses import dataclass

PRIO = {"G": 0, "P0": 1, "P1": 2, "P2": 3}
FREQ = {"showcase": 0, "low": 1, "med": 2, "high": 3}  # rarer wins


@dataclass
class MixState:
    gain: float = 1.0           # gain applied in the last block (end value)
    state: str = "on"           # on | suspended | wait (whitespace) | cut
    wait_until: float = 0.0     # whitespace end (state wait)
    fade_from: float | None = None  # fade-in start time (None = new effect, no fade)
    born: float = 0.0


@dataclass
class FocusScheduler:
    slots: int = 2
    whitespace_s: float = 0.08
    fade_in_s: float = 0.15
    blackout_s: float = 0.10
    gate_end: float = -1.0                   # end of the last G effect (blackout runs from here)
    seq: int = 0
    t: float = 0.0                           # block clock

    def _rank(self, e, s):
        m = e.mix
        return (PRIO.get(m.get("prio"), 3), FREQ.get(m.get("freq"), 2), -s.born)

    def process(self, effects, block_s: float) -> dict:
        """effects: playing EffectInst list (this block). Returns {id(e): (g_start, g_end)} for scheduled effects;
        effects missing from the result are not touched (bypass). Own block clock (render time can restart)."""
        now = self.t
        self.t += block_s
        # state lives on the effect (e._mix_state): ids of freed effects get reused by new ones (cut footsteps!)
        st = {}
        for e in effects:
            if getattr(e, "mix", None):
                s = getattr(e, "_mix_state", None)
                if s is None:
                    self.seq += 1
                    s = e._mix_state = MixState(born=now + self.seq * 1e-9)
                st[id(e)] = s  # id only as a key within this call (all effects alive here)
        sched = [e for e in effects if id(e) in st]
        gated = [e for e in sched if e.mix.get("prio") == "G" and st[id(e)].state != "cut"]
        if gated:
            self.gate_end = now + block_s  # extended while a G effect plays
        blackout = not gated and now < self.gate_end + self.blackout_s
        ranked = sorted((e for e in sched if st[id(e)].state != "cut"), key=lambda e: self._rank(e, st[id(e)]))
        top = set()
        if gated:
            top = {id(e) for e in gated[: self.slots]}
        elif not blackout:
            top = {id(e) for e in ranked[: self.slots]}
        after_blackout = self.gate_end >= 0 and now < self.gate_end + self.blackout_s + 2 * block_s
        out = {}
        for e in sched:
            s = st[id(e)]
            g0 = s.gain
            if s.state == "cut":
                g1 = 0.0
            elif id(e) in top:
                if s.state == "suspended":  # comes back: silence first (the blackout already was one)
                    s.state = "wait"
                    s.wait_until = now + (0.0 if after_blackout else self.whitespace_s)
                if s.state == "wait" and now + block_s > s.wait_until:
                    s.state, s.fade_from = "on", s.wait_until
                if s.state == "wait":
                    g1 = 0.0
                elif s.fade_from is None or self.fade_in_s <= 0:
                    g1 = 1.0  # new effect: full at once (no added latency)
                else:
                    g1 = min(1.0, max(0.0, (now + block_s - s.fade_from) / self.fade_in_s))
            else:
                if e.mix.get("type", "static") == "static":
                    s.state = "cut"  # a short event that lost its slot is gone (no late replay)
                    e.release()
                else:
                    s.state = "suspended"  # loop / dynamic: keeps running silently (virtual voice)
                g1 = 0.0
            s.gain = g1
            out[id(e)] = (g0, g1)
        return out

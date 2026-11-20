"""Focus scheduler (workstation/mixer.py) + engine integration (Settings.mix)."""
import numpy as np

from workstation import sc2026 as sc
from workstation.engine import HapticEngine, Settings
from workstation.mixer import FocusScheduler

B = 0.01  # block


class Fx:
    def __init__(self, prio, type="loop", freq="med"):
        self.mix = {"prio": prio, "type": type, "freq": freq}
        self.released = False

    def release(self):
        self.released = True


def run(m, effs, blocks):
    g = None
    for _ in range(blocks):
        g = m.process(effs, B)
    return g


def test_two_slots_higher_priority_suspends_lowest_loop_and_onset_is_immediate():
    m = FocusScheduler(slots=2)
    amb1, amb2 = Fx("P2"), Fx("P2")
    run(m, [amb1], 3)
    g = run(m, [amb1, amb2], 1)
    assert g[id(amb1)] == (1.0, 1.0) and g[id(amb2)] == (1.0, 1.0)
    act = Fx("P0", "static")
    g = m.process([amb1, amb2, act], B)
    assert g[id(act)] == (1.0, 1.0)              # no fade-in, no delay for the new focus
    assert g[id(amb1)] == (1.0, 0.0)             # older ambience out within one block
    assert g[id(amb2)] == (1.0, 1.0) and not amb1.released  # loop suspended, not ended


def test_static_that_loses_its_slot_is_cut_for_good():
    m = FocusScheduler(slots=2)
    a, b = Fx("P0", "static"), Fx("P1", "static")
    run(m, [a, b], 1)
    step = Fx("P2", "static", "high")
    g = m.process([a, b, step], B)
    assert g[id(step)] == (1.0, 0.0) and step.released
    g = run(m, [step], 3)                        # slots free again: a cut event does not come back
    assert g[id(step)] == (0.0, 0.0)


def test_suspended_loop_returns_after_whitespace_with_fade_in():
    m = FocusScheduler(slots=1, whitespace_s=0.08, fade_in_s=0.15)
    amb, act = Fx("P2"), Fx("P0", "static")
    run(m, [amb], 2)
    run(m, [amb, act], 5)
    gains = [m.process([amb], B)[id(amb)][1] for _ in range(30)]  # act ended
    silent = next(i for i, x in enumerate(gains) if x > 0)
    assert 7 <= silent <= 9                      # ~80 ms whitespace
    full = next(i for i, x in enumerate(gains) if x >= 1.0)
    assert 13 <= full - silent + 1 <= 16         # ~150 ms fade-in
    assert all(np.diff(gains[silent:full + 1]) > 0)


def test_hit_on_link_gates_everything_then_blackout():
    m = FocusScheduler(slots=2, blackout_s=0.1, whitespace_s=0.08)
    amb, step, hit = Fx("P2"), Fx("P2", "static", "high"), Fx("G", "static", "low")
    run(m, [amb, step], 2)
    g = m.process([amb, step, hit], B)
    assert g[id(hit)] == (1.0, 1.0) and g[id(amb)][1] == 0.0 and g[id(step)][1] == 0.0 and step.released
    run(m, [amb, hit], 10)
    new = Fx("P0", "static")                     # an event during the blackout is gated too
    after = [m.process([amb, new] if i == 3 else [amb], B) for i in range(30)]
    assert after[3][id(new)][1] == 0.0
    back = next(i for i, g in enumerate(after) if g[id(amb)][1] > 0)
    assert 9 <= back <= 12                       # blackout ~0.1 s, no extra whitespace on top


def test_new_effect_reusing_a_freed_id_is_not_cut():
    m = FocusScheduler(slots=1)
    keep = Fx("P0", "static")
    step = Fx("P2", "static", "high")
    run(m, [keep, step], 1)                      # step cut
    old = id(step)
    del step
    news = [Fx("P2", "static", "high") for _ in range(50)]  # one of these usually lands on the freed address
    for s in news:
        g = m.process([s], B)
        assert g[id(s)] == (1.0, 1.0), "new effect inherited a cut state"  # (address reuse likely, not guaranteed)
    assert old  # noqa: the freed id, kept for debugging


def test_unscheduled_effects_bypass():
    m = FocusScheduler(slots=1)

    class Plain:
        pass

    p, a = Plain(), Fx("P0", "static")
    g = m.process([p, a, Fx("P1", "static")], B)
    assert id(p) not in g and g[id(a)] == (1.0, 1.0)


def _peaks(eng, freqs, sr=8000):
    y = np.concatenate(eng.rec["grip_l"]) + np.concatenate(eng.rec["grip_r"])
    sp = np.abs(np.fft.rfft(y * np.hanning(len(y))))
    f = np.fft.rfftfreq(len(y), 1 / sr)
    return [sp[np.argmin(np.abs(f - x))] for x in freqs]


def test_engine_mix_on_mutes_the_lowest_loop_and_off_sums_all():
    def tone(fq):
        return {"layers": [{"gen": "tone", "p": {"freq": fq}, "pos": {"x": 0, "y": 0}, "dur": 5.0,
                            "env": {"a": 0.001}}]}
    res = {}
    for on in (False, True):
        eng = HapticEngine(sc.LogSink(), Settings(eq=False, limiter_drive=0.0, mix=on, mix_slots=2), record=True)
        for fq, prio in ((60, "P2"), (90, "P1"), (130, "P0")):
            eng.play(tone(fq), seed=1).mix = {"prio": prio, "type": "loop", "freq": "med"}
        eng.render_offline(0.5)
        res[on] = _peaks(eng, (60, 90, 130))
    off, on = res[False], res[True]
    assert min(off) > 0.2 * max(off)
    assert on[0] < 0.02 * on[2] and on[1] > 0.5 * on[2]

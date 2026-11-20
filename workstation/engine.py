"""Realtime engine: mixes effects, streams PCM, dispatches firmware voices.

One loop thread:
  render 10 ms blocks ahead (queue_ms) → per-actuator FIFOs
  send paced packets: grips 0x88 (both), pads 0x89 per pad
  per-actuator EQ from LDV (eq.py), pads resampled to the real pad clock (rate × PAD_CLOCK)
  dispatch voice layers as parametric reports (0x82/0x81/0x83/0x84)
  re-arm streams every 3 s
"""
from __future__ import annotations

import threading
import time
import wave
from dataclasses import dataclass, field

import numpy as np

from . import dsp, sc2026 as sc
from .effects import SR, Ducker, EffectInst, _ramp, decimate_pad
from .mixer import FocusScheduler
from .eq import Curves, EqChain, FracResampler
from .sc2026 import ACTUATORS, GL, GR, PL, PR

BLOCK = 80  # 10 ms @ 8 kHz

# per-link defaults: (grip rate, pad rate or 0 = no pad PCM)
# BT: LiveHaptics needed 1 kHz on Linux; PadForge says no PCM on BT at all → test.
LINK_RATES = {"usb": (8000, 4000), "puck": (4000, 2000), "bt": (1000, 0), "dry": (8000, 4000)}


@dataclass
class Settings:
    master_db: float = 0.0
    intensity: float = 1.0       # user haptics intensity 0..1 (VR menu slider): linear amplitude, 0 = silent
    mix: bool = False            # focus scheduler (workstation/mixer.py) for effects with .mix (bridge); off = old sum
    mix_slots: int = 2           # effects felt at once
    mix_whitespace_s: float = 0.08  # silence before a suspended loop comes back
    mix_fade_in_s: float = 0.15
    mix_blackout_s: float = 0.10    # after a hit on Link (prio G): nothing else
    drive: float = 0.5           # live game-state slider
    queue_ms: float = 30.0       # render-ahead (host latency)
    voice_delay_ms: float = 0.0  # align voices with PCM (from latency tests)
    pads_pcm: bool = True        # A/B: pad waveforms
    grips_pcm: bool = True
    voices: bool = True          # A/B: firmware layering
    spatial: bool = True         # A/B: 4-actuator distribution vs equal
    mask: dict = field(default_factory=lambda: {a: True for a in ACTUATORS})
    pad_report: str = "0x89"     # or "0x87" (to test)
    pos_override: tuple | None = None  # GUI puck (x, y)
    limiter_drive: float = 1.5
    limiter_knee: float = 0.8    # knee_limit: linear below (output units); 0 = old tanh soft_clip (A/B)
    eq_grip_cap_hz: float = 150.0  # grips: no EQ boost above this beyond its value here (audible >300 Hz); 0 = off
    eq_pad_low_cap_hz: float = 0.0  # pads: no EQ boost below this beyond its value here (pads can't play <~140 Hz;
    #                                 the +6 dB makeup there only fills the limiter: explosion/projectile peaks). 0 = off
    eq: bool = True              # A/B: LDV EQ (level-matched)
    eq_depth: float = 0.5        # 0..1 of the flat-velocity curve (1 = flat velocity, kills grip rumble band)
    eq_level: int = -12          # which measured level's curve (grip resonance shifts with level)


class Stream:
    def __init__(self, targets, rate, chunk):
        self.targets, self.rate, self.chunk = targets, rate, chunk
        self.fifo = {t: np.zeros(0) for t in targets}
        self.next_send = 0.0
        self.sent = 0
        self.underruns = 0

    def push(self, act, x):
        self.fifo[act] = np.concatenate([self.fifo[act], x])

    def ready(self):
        return all(len(self.fifo[t]) >= self.chunk for t in self.targets)

    def pop(self):
        out = {}
        for t in self.targets:
            out[t], self.fifo[t] = self.fifo[t][:self.chunk], self.fifo[t][self.chunk:]
        return out


class HapticEngine:
    def __init__(self, sink: sc.Sink, settings: Settings | None = None, record: bool = False,
                 grip_rate: int | None = None, pad_rate: int | None = None):
        self.sink = sink
        self.s = settings or Settings()
        link = getattr(sink, "link", "usb")
        self.grip_rate, self.pad_rate = LINK_RATES.get(link, (8000, 4000))
        self.grip_rate = grip_rate or self.grip_rate
        self.pad_rate = self.pad_rate if pad_rate is None else pad_rate
        self.grip_fmt = sc.fmt(sc.ENC_ULAW, self.grip_rate)
        self.pad_fmt = sc.fmt(sc.ENC_ULAW, self.pad_rate) if self.pad_rate else None
        self.grips = Stream((GL, GR), self.grip_rate, 31)
        # pads consume rate × PAD_CLOCK (≈ 3906/s at "4 kHz") → pace and resample to that
        self.pad_rate_eff = self.pad_rate * sc.PAD_CLOCK
        self.pads = Stream((PL, PR), self.pad_rate_eff or 1, 61 if self.s.pad_report == "0x89" else 62)
        self.pad_rs = {a: FracResampler(SR, self.pad_rate_eff) for a in (PL, PR)} if self.pad_rate else {}
        self.curves = Curves()
        self.eq: EqChain | None = None
        self.rebuild_eq()
        self.effects: list[EffectInst] = []
        self.lock = threading.Lock()
        self.levels = {a: 0.0 for a in ACTUATORS}
        self.lim_peak = {a: 0.0 for a in ACTUATORS}  # max limiter input (after small-signal gain), see limiter_peaks
        self._int_prev = None  # intensity of the last block (ramp)
        self.prio_duck = {}  # priority -> {act: Ducker} (effects with duck_others key lower priorities)
        self.mixer = FocusScheduler()
        self.voice_log: list = []
        self.pending_voices: list = []  # (due_time, report)
        self.record = record
        self.rec = {a: [] for a in ACTUATORS}
        self._run = False
        self._t = None
        self.t_render = 0.0
        self.t0 = 0.0
        self.last_arm = 0.0

    # --- control ----------------------------------------------------------------
    def rebuild_eq(self):
        """Call after changing eq_depth / eq_level (fits PEQ, ~0.2 s)."""
        self.eq = EqChain(self.curves, SR, self.s.eq_level, self.s.eq_depth, self.s.eq_grip_cap_hz,
                          self.s.eq_pad_low_cap_hz)

    def play(self, preset: dict, seed=None, gain: float = 1.0) -> EffectInst:
        e = EffectInst(preset, seed, self.s.pos_override, gain)
        with self.lock:
            self.effects.append(e)
        return e

    def release_all(self):
        with self.lock:
            for e in self.effects:
                e.release()

    def stop_all(self):
        with self.lock:
            self.effects.clear()
        self.prio_duck.clear()
        for r in [sc.rpt_command("pads", sc.CMD_STOP), sc.rpt_tone_stop("grips"), sc.rpt_tone_stop("pads")]:
            self.sink.write(r)

    def arm(self):
        w = self.sink.write
        w(sc.rpt_stream_cfg("grips", False))
        w(sc.rpt_stream_cfg("pads", False))
        time.sleep(0.01)
        if self.s.grips_pcm:
            w(sc.rpt_stream_cfg("grips", True, self.grip_fmt))
        if self.s.pads_pcm and self.pad_fmt is not None:
            w(sc.rpt_stream_cfg(PL, True, self.pad_fmt))
            w(sc.rpt_stream_cfg(PR, True, self.pad_fmt))
        self.last_arm = time.perf_counter()

    def start(self):
        self.arm()
        self._run = True
        self.t0 = time.perf_counter()
        self.t_render = self.t0
        self.grips.next_send = self.pads.next_send = self.t0
        self._t = threading.Thread(target=self._loop, daemon=True)
        self._t.start()

    def stop(self):
        self._run = False
        if self._t:
            self._t.join(timeout=1)
        self.stop_all()
        self.sink.write(sc.rpt_stream_cfg("grips", False))
        self.sink.write(sc.rpt_stream_cfg("pads", False))

    # --- rendering ----------------------------------------------------------------
    def render_block(self, now_render: float):
        s = self.s
        mix = {a: np.zeros(BLOCK) for a in ACTUATORS}
        with self.lock:
            effs = list(self.effects)
        rendered, all_voices = [], []
        for e in effs:
            if s.pos_override is not None:
                e.pos_override = s.pos_override
            out, voices = e.render(BLOCK, s.drive if e.drive is None else e.drive, s.spatial)
            rendered.append((e, out))
            all_voices.append(voices)
        muted = set()
        if s.mix:  # focus scheduler: per-effect gain (block ramp); muted effects keep rendering (virtual voices)
            m = self.mixer
            m.slots, m.whitespace_s, m.fade_in_s, m.blackout_s = (s.mix_slots, s.mix_whitespace_s, s.mix_fade_in_s,
                                                                  s.mix_blackout_s)
            gains = m.process(effs, BLOCK / SR)
            for e, out in rendered:
                if id(e) in gains:
                    g0, g1 = gains[id(e)]
                    if g0 == 0.0 and g1 == 0.0:
                        muted.add(id(e))
                    if (g0, g1) != (1.0, 1.0):
                        r = _ramp(g0, g1, BLOCK)
                        for a in ACTUATORS:
                            out[a] = out[a] * r
        for (e, out), voices in zip(rendered, all_voices):
            if id(e) in muted:
                continue
            if s.voices and s.intensity > 0:  # firmware voices have no PCM path: skip at 0, scale otherwise
                for off, kind, g, gdb, spec in voices:
                    due = now_render + off + s.voice_delay_ms / 1000
                    for rep in self.voice_reports(kind, g, gdb + s.master_db + 20 * np.log10(s.intensity), spec):
                        self.pending_voices.append((due, rep))
                        self.voice_log.append((due - self.t0, kind, rep.hex()))
        self._priority_duck(rendered)
        for e, out in rendered:
            for a in ACTUATORS:
                mix[a] += out[a]
        with self.lock:
            self.effects = [e for e in self.effects if not e.finished]
        m = dsp.db(s.master_db) * self._intensity_ramp()
        eq = self.eq if s.eq else None
        for a in ACTUATORS:
            x = mix[a] * m
            if eq is not None:
                x = eq(a, x)
            if s.mask[a] and s.limiter_drive > 0:
                pk = float(np.max(np.abs(x))) * s.limiter_drive / np.tanh(s.limiter_drive)
                if pk > self.lim_peak[a]:
                    self.lim_peak[a] = pk
            if not s.mask[a]:
                x = np.zeros(BLOCK)
            elif s.limiter_knee > 0:
                x = dsp.knee_limit(x, s.limiter_drive, s.limiter_knee)
            else:
                x = dsp.soft_clip(x, s.limiter_drive)
            self.levels[a] = 0.8 * self.levels[a] + 0.2 * float(np.sqrt(np.mean(x * x)))
            if self.record:
                self.rec[a].append(x)
            if a in (GL, GR):
                if self.grip_rate != SR:
                    x = decimate_pad(x, SR // self.grip_rate)
                self.grips.push(a, x)
            elif self.pad_rate:
                self.pads.push(a, self.pad_rs[a](x))

    def _intensity_ramp(self):
        """User intensity (0..1, linear amplitude; own choice, a perceptual curve can come later), ramped over one
        block when it changes (no step)."""
        cur = min(1.0, max(0.0, float(self.s.intensity)))
        prev = cur if self._int_prev is None else self._int_prev
        self._int_prev = cur
        if prev == cur:
            return cur
        return prev + (cur - prev) * np.arange(1, BLOCK + 1) / BLOCK

    def limiter_peaks(self, reset: bool = False) -> dict:
        """Per actuator: peak limiter input since the last reset, in dB relative to the knee (0.8 output units,
        also used as reference in tanh mode). > 0 dB = the limiter is bending the signal there; None = silent.
        Idea: per-channel clip warning of Jellybit/DualSense-Haptic-Designer (MIT, README "Clips" marker);
        knee-relative metering is own."""
        knee = self.s.limiter_knee if self.s.limiter_knee > 0 else 0.8
        out = {a: (20 * np.log10(p / knee) if p > 1e-6 else None) for a, p in self.lim_peak.items()}
        if reset:
            self.lim_peak = {a: 0.0 for a in ACTUATORS}
        return out

    def _priority_duck(self, rendered):
        """Priority mix: an effect with "duck_others" pushes every lower-priority effect down per actuator while it
        plays (HDR-style, DICE Frostbite / Wwise HDR; VIBRATION_SOURCES.md §8). Duckers live in the engine, so the
        release tail survives the keying effect's end. PCM only; firmware voices are not ducked."""
        keys = {}
        for e, out in rendered:
            if e.duck_others:
                k = keys.setdefault(e.priority, (e.duck_others, {a: 0.0 for a in ACTUATORS}))[1]
                for a in ACTUATORS:
                    k[a] = max(k[a], float(np.max(np.abs(out[a]))))
        for p, (spec, peak) in keys.items():
            if p not in self.prio_duck:
                ref = dsp.db(spec.get("ref_db", -20))
                self.prio_duck[p] = {a: Ducker(spec, ref, BLOCK / SR) for a in ACTUATORS}
        for p in list(self.prio_duck):
            d = self.prio_duck[p]
            peak = keys[p][1] if p in keys else {a: 0.0 for a in ACTUATORS}
            ramps = {a: d[a].step(peak[a], BLOCK) for a in ACTUATORS}
            for e, out in rendered:
                if e.priority < p:
                    for a in ACTUATORS:
                        out[a] *= ramps[a]
            if p not in keys and all(x.idle for x in d.values()):
                del self.prio_duck[p]

    def voice_reports(self, kind, g, gdb, spec) -> list[bytes]:
        """Map a voice + spatial gains to parametric reports. Actuators with
        gain > 0.35 get it; level scales with gain."""
        act = [a for a in ACTUATORS if g[a] > 0.35 and self.s.mask[a]]
        reps = []
        for a in act:
            lvl = gdb + 20 * np.log10(max(g[a], 1e-3) / 0.7071)
            if self.s.eq and kind in ("tone", "sweep"):
                f = spec.get("freq", 170) if kind == "tone" else np.sqrt(spec.get("f0", 400) * spec.get("f1", 120))
                lvl += self.curves.fw_db(a, f, self.s.eq_level, self.s.eq_depth)
            if kind in ("click", "strong"):
                if a in (PL, PR):
                    reps.append(sc.rpt_command(a, sc.CMD_STRONG if kind == "strong" else sc.CMD_CLICK, lvl))
                else:  # grips have no click → short pulse
                    reps.append(sc.rpt_pulse(a, spec.get("on_us", 4000)))
            elif kind == "pulse":
                reps.append(sc.rpt_pulse(a, spec.get("on_us", 4000), spec.get("off_us", 0), spec.get("repeat", 1)))
            elif kind == "tone":
                reps.append(sc.rpt_tone(a, spec.get("freq", 170), spec.get("dur_ms", 60), lvl,
                                        spec.get("lfo_hz", 0), spec.get("lfo_depth", 0)))
            elif kind == "sweep":
                reps.append(sc.rpt_sweep(a, spec.get("dur_ms", 200), spec.get("f0", 400), spec.get("f1", 120), lvl))
        return reps

    # --- loop -------------------------------------------------------------------------
    def _send_stream(self, st: Stream, now: float, grips: bool):
        if st.rate <= 1:
            return
        period = st.chunk / st.rate
        if now - st.next_send > 0.2:  # fell behind badly → resync
            st.next_send = now
        while st.next_send <= now:
            if not st.ready():
                st.underruns += 1
                st.next_send += period
                continue
            data = st.pop()
            if grips:
                if self.s.grips_pcm:
                    self.sink.write(sc.rpt_push_grips(dsp.ulaw_encode(data[GL]), dsp.ulaw_encode(data[GR])))
            elif self.s.pads_pcm:
                tbl = getattr(self.sink, "push_table", sc.PUSH_STOCK)
                push = sc.rpt_push_partial if self.s.pad_report == "0x89" else sc.rpt_push_full
                if getattr(self.sink, "pr_fixed", False):
                    for a in (PL, PR):
                        self.sink.write(push(a, dsp.ulaw_encode(data[a]), tbl))
                else:  # stock fw: no right-pad-only push → mono pads via selector 5
                    self.sink.write(push("pads", dsp.ulaw_encode(0.5 * (data[PL] + data[PR])), tbl))
            st.sent += 1
            st.next_send += period

    def _loop(self):
        while self._run:
            now = time.perf_counter()
            while self.t_render < now + self.s.queue_ms / 1000:
                self.render_block(self.t_render)
                self.t_render += BLOCK / SR
            # voices due
            if self.pending_voices:
                due = [v for v in self.pending_voices if v[0] <= now]
                if due:
                    self.pending_voices = [v for v in self.pending_voices if v[0] > now]
                    for _, rep in due:
                        self.sink.write(rep)
            # streams: the PCM for time T was rendered queue_ms early; send at real rate
            self._send_stream(self.grips, now, True)
            self._send_stream(self.pads, now, False)
            if now - self.last_arm > 3.0:
                fmt_g = self.grip_fmt
                if self.s.grips_pcm:
                    self.sink.write(sc.rpt_stream_cfg("grips", True, fmt_g))
                if self.s.pads_pcm and self.pad_fmt is not None:
                    self.sink.write(sc.rpt_stream_cfg(PL, True, self.pad_fmt))
                    self.sink.write(sc.rpt_stream_cfg(PR, True, self.pad_fmt))
                self.last_arm = now
            time.sleep(0.0007)

    # --- offline (dry run / tests) -------------------------------------------------
    def render_offline(self, seconds: float):
        t = 0.0
        while t < seconds:
            self.render_block(t)
            t += BLOCK / SR

    def write_wav(self, path: str):
        """4 ch @ 8 kHz: grip_l, grip_r, pad_l, pad_r."""
        data = np.stack([np.concatenate(self.rec[a]) if self.rec[a] else np.zeros(1) for a in ACTUATORS], axis=1)
        pcm = np.clip(data * 32767, -32768, 32767).astype("<i2")
        with wave.open(path, "wb") as w:
            w.setnchannels(4)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes(pcm.tobytes())

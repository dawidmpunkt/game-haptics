# Haptic design: audio-filter vs. synthesis, perception, effect catalog

## 1. Filter the game audio, or replace it?

**Short answer from the literature and from existing tools: both, layered.
Audio-filtering alone is the weakest option.**

Why raw/filtered audio feels wrong:
- Sound is what the *air* carries. Touch feels what the *solid/skin* carries.
  Rain on a roof sounds like broadband hiss, but a drop on your hand is a single
  damped impulse. A hiss low-passed to 250 Hz is just mush.
- Skin is a different sensor: the Pacinian channel peaks around **200–300 Hz** and is
  nearly blind above ~800–1000 Hz. Below ~50 Hz the "flutter" channel (Meissner)
  dominates. Pitch discrimination is poor. **Envelope (attack, decay, rhythm) and
  roughness matter far more than spectrum.** *(Textbook psychophysics; cite
  properly when writing up.)*
- An LRA is a resonator (LDV: grip peak 38–71 Hz, trackpad 263 Hz;
  `measurements/ldv/LDV_EQ.md`). Off-resonance energy is mostly lost, and a sharp click needs
  *overdrive + active braking*, not the audio transient. A "haptic click" is a
  1–3 cycle burst at resonance with a hard stop.

What research does:
| Approach | Work | Takeaway |
|---|---|---|
| Rule-based perceptual conversion | Lee & Choi, *Real-time perception-level translation from audio signals to vibrotactile effects*, CHI 2013 (from memory, verify) | Convert *loudness/roughness* features, not waveforms |
| **Selective conversion for games** | Yun et al., [Generating Real-Time, Selective, and Multimodal Haptic Effects from Sound for Gaming](https://consensus.app/papers/details/w:ae6acb9b-e1a7-4d44-b783-4fa2fb5bf524/?utm_source=claude_code), CHI 2023 | A classifier decides per sound: *vibration*, *impact*, or both. Beat SOTA in RPG+FPS user study |
| Semantic events from sound | Yun et al., [Real-time Semantic Full-Body Haptic Feedback Converted from Sound for VR Gameplay](https://consensus.app/papers/details/w:d7d33d26-cf6d-4a59-bfdd-a57b6f2e6cd3/?utm_source=claude_code), CHI 2025 | LSTM detects gunfire/explosion/hit, then plays *designed* patterns. Better than plain conversion |
| Learned conversion | [Sound2Hap](https://consensus.app/papers/details/w:6685f7e9-d60e-4e88-b1e2-bbaf1e391f92/?utm_source=claude_code), CHI 2026 (arXiv 2601.12245) | 34 participants × 1000 sounds: **no rule-based algorithm consistently preferred**. CNN autoencoder trained on ratings wins. Low latency |
| Real-time generation | HaptoFlow (arXiv 2608.01974), flow matching for VR vibrotactile | Generative, real-time |
| Textures | Romano & Kuchenbecker, [Creating Realistic Virtual Textures from Contact Acceleration Data](https://consensus.app/papers/details/w:62f52863-3772-4d30-ad35-0b113940ed67/?utm_source=claude_code), 2011; Heravi et al. 2024 | Texture = **noise shaped by an LPC/spectral model, driven by speed and force**. Works for gravel/grass/metal |
| Spatial illusions | [Phantom sensation thresholds](https://consensus.app/papers/details/w:13bf3b55-27a3-4cdf-9811-bc6a7f0e1712/?utm_source=claude_code) 2024; [Cutaneous rabbit vs funneling, hand-held](https://consensus.app/papers/details/w:1429376b-b140-456a-ae95-abd7b7e6d083/?utm_source=claude_code) 2024; [AHM vs funneling](https://consensus.app/papers/details/w:ba1da8eb-6cf7-43f9-a400-8e451c780f84/?utm_source=claude_code) 2025; Israr & Poupyrev *Tactile Brush* CHI 2011 | Moving phantom between 2 hand-held actuators works. Min ~20 % travel to perceive. Rabbit ISOI ≈190 ms upper bound. Longer = more continuous |
| Spatial rendering | Haptic Tracing (arXiv 2508.19703), VibraForge (arXiv 2409.17420) | Ray-tracing-like spatial haptics. Prototyping toolkit for multi-actuator layouts |

Industry effect models worth copying *as data formats/ideas* (licenses to check):
- **Apple Core Haptics / AHAP**: events = *transient* (intensity, sharpness) or
  *continuous* (intensity, sharpness, duration) + parameter curves.
- **Lofelt / Meta "Nice Vibrations" `.haptic`** (open-sourced 2022, check license):
  amplitude envelope + frequency envelope + "emphasis" points (= transients).
These map nicely onto the firmware voices: continuous → PCM/tone voice,
transient/emphasis → click/tick/pulse voice, layered by firmware summing.

### Proposed answer **[own idea]**: three layers, mixed per game
1. **Designed effects (event-driven)**: highest fidelity. Rain, parry, weapons,
   footsteps from game hooks or from a sound-event classifier (Yun 2023/2025 style).
2. **Synthesized "physical" textures**: parametric generators driven by game
   state (speed, surface, rain intensity, RPM). These are not audio.
3. **Filtered audio bed** (optional, low gain): LiveHaptics-style, ducked whenever
   1/2 play. Gives "everything else" some body.
Audio-to-haptic shaping rules for layer 3 (combined from DS5Dongle, LiveHaptics,
literature): envelope-follow per band → **re-synthesize on a carrier at actuator
resonance** (DS5Dongle: 90 Hz carrier; grip LDV peak 38–71 Hz → test 50–90 Hz), transient detector →
firmware click voice, LP ≤ 250–500 Hz on grips, noise gate, compressor.

## 2. Spatial model (4 actuators)

```
        [TP-L]  ·····  [TP-R]        upper: trackpads, PWM 4 kHz, ≤2 kHz content, "light accent / fine texture"
           \               /
          [GRIP-L] ··· [GRIP-R]      lower: palms, I2S 8 kHz, ≤4 kHz content, "body / power"
```
Effect position = (x ∈ [−1 L … +1 R], y ∈ [0 palm … 1 thumb/pad]).
Gains per actuator = bilinear (or energy-preserving sqrt) panning, the same idea as
4-speaker VBAP. Moving effects = position curves over time (funneling).
Examples: wind sweeping from the pads into the palms = y: 1→0 over ~600 ms;
projectile right→left = x: +1→−1 with a Doppler-ish frequency drop; left hit =
x = −1, sharp transient + short grip PCM thump.
Caveat: pads are touched by thumbs only while thumbs rest there. Optionally
use capacitive pad-touch state to re-route pad content to the grips.

## 3. Effect catalog (first draft)

| Effect | Generator | Actuators / position | Notes |
|---|---|---|---|
| Rain (light) | Poisson grains: 1–3 cycle bursts @~250 Hz, random gain −20…−8 dB, rate 5–20/s | pads mostly (y≈0.8), random x | "droplets on thumbs" |
| Heavy rain | grain rate 40–100/s, overlapping + low-gain filtered noise bed on grips | all 4 | density ∝ rain intensity |
| Thunder | 25–60 Hz swell (attack 200 ms, decay 2–3 s) + random rumble modulation | grips both, delayed after flash | distance → delay + LP |
| Explosion | transient click (all) + 40–80 Hz decaying body + noise tail | starts pads → sweeps to palms, x = direction | big = longer, lower |
| Wind | LP-noise with slow gust envelope | pads → grips sweep by gust, x = wind dir | |
| Engine | harmonic stack at RPM/60·cylinders/2, + roughness noise ∝ load | grips; pads get high harmonic at redline | continuous voice |
| Machinery | periodic pattern (pulse-train voice) + jitter | grips, x by source position | |
| Ambience | very low-gain textures (room tone, crowd) | grips | ducked by everything |
| Footsteps grass | soft LP-noise burst 60–120 ms, slow attack | grips, alternating L/R with step | synced to step event |
| Footsteps metal | ringing 1–2 kHz decaying tone + click | pads + grips | resonance = "clang" |
| Footsteps gravel | 3–8 irregular micro-clicks within 80 ms | pads + grips | |
| Perfect parry | single firmware **strong click** on both pads + 1-cycle grip thump, ≤10 ms after event | pads + grips, centered | must be *sharp*: latency matters |
| Charging weapon / bow draw | tone with rising freq + LFO depth + gain ramp, tied to trigger travel | pad on trigger side → grip as tension grows | release = click + decay |
| Hit from left | strong left transient + body, weak right (−12 dB) | x = −1 | |
| Projectile R→L | moving phantom x: +1→−1 over flight time | pads (fast/light) | |
| Electric shock | pulse-train voice: 2–4 ms on / 15–30 ms off, irregular | all, jittered | |
| Weapons | per-weapon recipe: click sharpness + body freq + decay (pistol short/high, shotgun broad/low, rifle mid repeating) | trigger side emphasized | |

## 4. Latency budget (HYPOTHESIS, measure first)
Parry/impacts need < ~30–50 ms end-to-end to feel causal. Reported PCM path ≈80–100 ms,
but this is **unclear**: RenHDrum measured grip PCM vs pad `0x83` tone only ~8 ms
apart, and LiveHaptics itself primes ~24 packets (≈93 ms) host-side. So the delay
may be host queueing, not firmware.
Hypothesis: transients via parametric voices (0x82/0x81/0x83) are faster than PCM.
→ Latency is the workstation's **first measurement** (parametric vs PCM, with and
without `0x44` pacing / shallow queue).

**Measured (Haptictest, mic sweep IR, 2026-10-02, 16-bit PCM, host-clock pacing):** grips 27–29 ms,
pads 91 ms. Pad runs had ~120 overruns (pad clock 3906 Hz vs 4000/s sent) → buffer full → likely the
91 ms. Fw tone (`0x83`) latency not measured.

# LDV: response, EQ, distortion

Data: Polytec LDV, 2026-10-02 / 10-07, laptop. Raw + per-run plots: `~/Documents/Projects/Haptictest/ldv_results/` (not in repo, 85 MB).
Script: `analysis/ldv_eq.py` → this folder. Left actuators only.

Axes: **Z** normal to surface (towards user), **Y** up/down, **X** left/right.
Values: velocity peak of the fundamental, vector sum |Z,Y,X|, dB re 1 mm/s.

![EQ curves](eq_curves.png)

## Key facts
| | SC grip LRA | SC trackpad | Deck trackpad |
|---|---|---|---|
| Peak | 38 Hz (−18) → 71 Hz (0 dB) | 263 Hz | 170 Hz (only from 0 dB on) |
| Main axis | **Y up/down** (tangential) | **Y up/down** (tangential), 20–30 dB > Z | **X left/right** |
| Flat-able band (24 dB cut) | 20–340 Hz (−18), 20–1700 Hz (0 dB) | ~140–420 Hz | level-dependent |
| Clean (THD < 10 %) up to 0 dB | ~32–280 Hz | ~140–1000 Hz | above ~330 Hz |
| Level-driven distortion | < 30 Hz from −12 (PCM) | < 60 Hz (weak fundamental) | 95–145, 214–226 Hz |
| Clock | exact | **×0.9766 → pad clock ≈ 3906 Hz** (PCM *and* fw tones) | exact |
| PCM vs fw tone level | same (≤ 0.1 dB) | same | – |

→ Both SC actuators vibrate mainly **tangentially** (shear). Fits De Pra 2022: tangential threshold doesn't depend on grip force.
→ Grip = rumble body 35–95 Hz. Pad = narrow resonator ~140–420 Hz.
→ Pad clock 3906 Hz ⇒ host must pace pad PCM at 3906/s, not 4000/s. Likely cause of the pad PCM overruns.

## Units: how to state intensity
Two parts: **command** (what we send) + **output** (what the surface does). Not "re max fw gain": +24 dB is unmeasured, fw 0 dB already = PCM full scale, output depends strongly on f.

| Layer | Unit | Note |
|---|---|---|
| Command, PCM | **dBFS**, sine peak re full scale | |
| Command, fw tone `0x83` | **dB re fw 0 dB** (int8 −23…+24) | fw 0 dB = PCM 0 dBFS (≤ 0.1 dB). Measured −18…0 only |
| Output | **velocity mm/s peak** (LDV), \|Z,Y,X\| | `vel_mm_s_*` |
| | **displacement µm peak** = v / 2πf | `disp_um_*`. Perception papers (Verrillo: dB re 1 µm) |
| | **acceleration m/s² peak** = v · 2πf | `acc_m_s2_*`. ISO 5349 (hand-arm), rms + weighting there |
| Perceived | **dB SL** = dB above detection threshold at f | needs threshold curve (TODO) |

Unloaded (no hand). A thumb/palm damps a lot, pad most.

| Example (0 dB) | f | Velocity | Displacement | Acceleration |
|---|---|---|---|---|
| SC pad (fw tone) | 263 Hz | 333 mm/s | 202 µm | 549 m/s² (~56 g) |
| SC grip (PCM) | 71 Hz | 123 mm/s | 275 µm | 55 m/s² (~5.6 g) |

Full statement: *"fw gain −12 dB, 263 Hz → 113 mm/s peak (Y), unloaded"* (+ later: *≈ X dB SL*).

## EQ curve
File: `eq_curves.json` (all actuators, modes, levels), CSV per actuator/mode for own plots.

- `resp_db`: response per level.
- `eq_db`: **cut-only** gain to apply at f (≤ 0 dB). Everything louder than *peak − 24 dB* is cut down to that floor → flat velocity inside `flat_band_hz`, no boosts, no clipping.
- Smoothed 3 points (≈ ¼ oct). `flat_level_db` = resulting flat level.
- **Grip EQ is level-dependent** at 30–80 Hz (resonance moves 38 → 71 Hz). Pick by drive level or interpolate. Pad: same shape at all levels.

**Flat velocity ≠ flat feel.** Skin is much less sensitive below ~100 Hz. Flat velocity cuts the grip's rumble band by ~24 dB.
- flat velocity: right for *sound* through the actuators, and as the physical reference.
- haptics: needs a perceptual target (threshold curve, e.g. Morioka & Griffin hand-held handles, Verrillo). **TODO, not sourced yet.** Until then: EQ depth 0–100 %.

## In the workstation
`workstation/eq.py`: 8 peaking biquads per actuator fitted to `eq_db` (RMS error < 1 dB in band), depth 0–100 % (default 50), makeup gain, pad clock resampler. See `workstation/README.md`.

## Distortion
![THD](thd.png)

THD = H2–H5 vs H1, all 3 axes, harmonics only where SNR ≥ 30 dB.
- **level-driven** = THD > 10 % *and* ≥ 2× THD at the lowest level.
- **baseline** = THD > 10 % already at lowest level. Weak fundamental, harmonics land on a resonance (e.g. pad 90 Hz → H3 270 Hz). Hypothesis.

| Actuator | Level-driven onset | Baseline high (any level) |
|---|---|---|
| SC grip | < 30 Hz: −12 dBFS (PCM), −6 dB (fw). 360–480 Hz: −12. single points 76/90/226 Hz at 0 | 285–340, 450–760 Hz |
| SC pad | 34–60 Hz: −12. 80–145 Hz: −6…0 (fw). **resonance 140–450 Hz: clean even at 0 dB** (< 1 % at 263 Hz) | 53–142 Hz |
| Deck pad | 0 dB: 127–143, 214–226 Hz. +6 dB: 80–320 Hz | 90–254 Hz |

→ Don't drive SC pads below ~140 Hz: output is mostly harmonics at the resonance (felt as ~265 Hz buzz).
→ Grip: avoid < 30 Hz above −12 dBFS.
- Velocity THD. On acceleration, higher harmonics weigh more.
- Onsets resolved only in 6 dB steps.

## Is the raw data needed?
| Question | Needs |
|---|---|
| Harmonic THD (H2–H5), −18…0 dB | **no**, `segments.csv` is enough (done here) |
| Rattle / non-harmonic buzz (Deck 150–190 Hz threshold) | raw `.pvd` |
| Ring-down / decay time per actuator (click design) | raw `.pvd` |
| Harmonics above H5 | raw `.pvd` |
| **Firmware gain > 0 dB** (fw goes to +24 dB; "strong hit" range) | **new measurement** |
| Finer onset (< 6 dB steps), fine scans around resonances | new measurement |
| Right-side actuators | new measurement |

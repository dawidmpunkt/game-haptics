# Vibration sources: what an effect should convey

Physics of how real events reach the body, mapped to what the SC can play. Researched 2026-11-18.
Perception, audio→haptics, textures: see `LITERATURE.md`. Per-preset targets: §4.

## 1. Model [own idea]
**Source → path → body → controller stand-in.** An effect should carry what survives the path:
onset + strength (event), ringing vs. dull (material), delay + low-pass (distance), side (direction), state (held effects).

SC can play: grips clean ~32–280 Hz (peak 38–71 Hz), pads ~140–420 Hz (resonance 263 Hz)
(`devices/steam-controller-2026/RESEARCH.md` §10).
→ **Physics below ~32 Hz becomes the envelope on a playable carrier**, not a tone
(same idea as "envelope on carrier" in `LITERATURE.md`; Marozeau 2026: fast envelope matters, fine structure barely).
Hand–arm: vibration below ~25–40 Hz travels up the arm (even amplified), above that it is damped in the hand;
grip force shifts this [Adewusi 2010](https://consensus.app/papers/details/w:de11bde0-b727-46f2-814f-fda219506c2c/?utm_source=claude_code), [Zhang 2022](https://consensus.app/papers/details/w:3d117dd0-b845-4981-874b-3a575754a10e/?utm_source=claude_code).
→ grips (low) = "whole arm / body"; pads (high) = "in the fingers".

## 2. Paths

| Path | Physics (sourced) | Render on SC |
|---|---|---|
| **Held object / impact** (sword, shield, hookshot, bow) | Tap = exponentially decaying sinusoid `A·v·e^(−Bt)·sin(2πft)`, f/B per material; perceptually tuned params differ from measured ones [Okamura 2001](https://consensus.app/papers/details/w:d86f52e1-3f30-403b-b66a-4b97d780501e/?utm_source=claude_code), [Wellman 1995](https://consensus.app/papers/details/w:df1a0a6e-aac9-4ca9-aee2-ccfcf7b7d3de/?utm_source=claude_code). Short transient on contact, scaled by impact velocity, makes hard things feel hard [Kuchenbecker 2005](https://consensus.app/papers/details/w:3eeeb332-79e9-4882-9332-1c5c2522f4e3/?utm_source=claude_code), TVCG 2006 version (verify authors/year), [Fiene 2007](https://consensus.app/papers/details/w:3d8d6639-84c1-4797-b86f-01e184e8afda/?utm_source=claude_code). Hardness/material judged mainly by **total spectral energy** of the tap [Zamani 2026, preprint](https://consensus.app/papers/details/w:b85811ea-3a03-4b09-a8c0-e7bb91821fed/?utm_source=claude_code). Stiff–stiff collisions need more range than vibration alone [Park 2019](https://consensus.app/papers/details/w:8d81ac2c-6097-4e59-9e2e-86ea9873f0ab/?utm_source=claude_code) | decaying sinusoid; metal = high f (pads), long decay; wood = mid f, short; soft = low f, very short. Gain ∝ hit strength |
| **Floor / ground** (footsteps, heavy enemies, landing, quake) | Footstep force 1–4 Hz; ground (seismic) response 20–90 Hz, site-specific; > 500 Hz part comes from friction/tangential force, independent of walking style [Ekimov 2006](https://consensus.app/papers/details/w:c1646697-162b-49d4-8675-4067bde92946/?utm_source=claude_code). Floors respond at pacing-rate harmonics, falling above ~5 Hz [Brownjohn 2015](https://consensus.app/papers/details/w:91db2584-0a2d-4094-ae28-5e82aa322b39/?utm_source=claude_code) | grip thump (carrier ~40–70 Hz) with step envelope = "heavy"; surface texture = short high grains on pads (gravel, metal). Distance → lower gain, less high part |
| **Air** (explosion, thunder, cannon) | Thunder — sources disagree: dominant **~200 Hz** in pressure records, no infrasound dominance ([Few 1967](https://consensus.app/papers/details/w:361eb6ac-18bf-4b38-a607-69bae6f8e235/?utm_source=claude_code), zero-crossings + spectra); source peak **34–36 Hz** inverted from seismic stations, ground motion > 20 Hz ([Hong 2022](https://consensus.app/papers/details/w:a9fdbc02-cd3a-4898-9592-5451bdea14b5/?utm_source=claude_code)); infrasound mainly from return strokes, no sharp peaks, spectrum shifts with distance ([Lacroix 2018](https://consensus.app/papers/details/w:f6dc48f4-000e-4422-b264-503304807067/?utm_source=claude_code)). Blasts: ground vibration mostly < 14 Hz [Faramarzi 2014](https://consensus.app/papers/details/w:2e91f284-d57b-433b-8694-eacaa4a53784/?utm_source=claude_code); far away the **air-pressure-induced ground shake dominates** and the ground (Rayleigh) wave arrives **before** the air wave (Norwegian blast study, InterNoise 2000 — verify, [record](https://consensus.app/papers/details/w:21d957e9-e225-44d3-83a1-3ac4a5de5dc1/?utm_source=claude_code)). Low-frequency sound is felt on/in the body [Hassan 2024](https://consensus.app/papers/details/w:fcf3d9c9-3387-4a08-bf03-8d0ae9b8213d/?utm_source=claude_code) | near: one hard onset everywhere + low grip body. Far [own idea]: weak early grip pre-rumble, then air thump delayed by d/340 m/s, low-passed. Thunder: rolling grip swell with slow envelope + some ~200 Hz pad grain at onset |
| **Water** (rain, splash, swim, boat) | Droplet: force rises ∝ √t, then decays exponentially [Mitchell 2019](https://consensus.app/papers/details/w:ad3ebf5d-381d-4314-a560-e24e44950a20/?utm_source=claude_code); impulse within ~2 ms, then 100–500 Hz ringing for ~20 ms [Kim 2026](https://consensus.app/papers/details/w:d8dc4f0a-dc53-4b0b-847d-1c187d31c0e6/?utm_source=claude_code). Boats: wave slams are impulsive, peaks 2–4 g on small fast craft [Samad 2021](https://consensus.app/papers/details/w:b0210a23-ecd4-4962-8499-0a1c12ea99b4/?utm_source=claude_code); rated with ISO 2631 VDV [Omer 2017](https://consensus.app/papers/details/w:545a0595-7f0f-48bd-b0d3-c5c4b92ae422/?utm_source=claude_code), [Engelbrecht 2023](https://consensus.app/papers/details/w:bf63e876-5676-4e47-8fc9-6bd36f63c366/?utm_source=claude_code) | rain = Poisson grains: 1–2 ms click + short 150–400 Hz ring on pads (current design fits). Boat = hull hum + **slam transients on wave hits** (grips), slow swell as envelope |
| **Contact sounds as model** | Modal synthesis: impact/scrape/roll from a few resonances per object [Zheng 2011](https://consensus.app/papers/details/w:5971be9c-4dca-4317-a5b3-3cfa245ab626/?utm_source=claude_code), Sound Design Toolkit lineage [Rath 2002](https://consensus.app/papers/details/w:a71adeac-4266-434b-9ba7-b9a37303d6e0/?utm_source=claude_code), scraping/rolling [Agarwal 2021](https://consensus.app/papers/details/w:0f30200a-75ac-4807-8fc0-636d8f16675f/?utm_source=claude_code) | [own idea] one modal recipe per material, used for both sound-matched and haptic decays |

## 3. Data and libraries

| Resource | What | License |
|---|---|---|
| [Penn HaTT](https://repository.upenn.edu/meam_papers/299) | 100 textures: tool force, speed, acceleration (10 s each) + models | **unresolved**: Penn = copyright + attribution; [McGill HAT-Box](https://srl.mcgill.ca/hat-box/tools/penn-haptic-texture-toolkit/) = non-commercial research |
| [LMT Haptic Texture DB (TUM)](https://www.ce.cit.tum.de/en/lmt/forschung/datensaetze/texture-database/) | 69 textures, tool accelerations, controlled + free-hand | not found, check download page |
| [ObjectFolder](https://github.com/rhgao/ObjectFolder) | 1000 objects, impact sound + touch (neural); "Real": 100 objects struck with impact hammer | CC BY 4.0 (meshes: own licenses); Real: check |
| [Structural vibration gait dataset](https://consensus.app/papers/details/w:f73ab56b-0654-43c9-9adc-e79653a77a62/?utm_source=claude_code) (Sci Data 2025) | geophone footsteps, 100 people, wood/carpet/cement, 1.5–4 m | check (Sci Data usually CC BY) |
| [PubDAS](https://consensus.app/papers/details/w:38008571-7ad1-4b00-8671-e64c90f59c83/?utm_source=claude_code) | ~90 TB fibre seismic (urban, mine, seafloor) | open; too big, low priority |
| [VibViz](https://www.cs.ubc.ca/labs/spin/vibviz) | 120 rated vibrations (.wav) + tags | tool code BSD; .wav license check |
| Meta Haptics SDK / [Haptics Studio](https://srl.mcgill.ca/hat-box/tools/haptics-studio/) | `.haptic` JSON format (amp + freq envelopes), 34 premade clips | SDK/Studio MIT; clip license unclear |
| Nice Vibrations / Feel | Lofelt-based Unity asset | Asset Store, not open |
| [Sound2Hap 2026](https://consensus.app/papers/details/w:6685f7e9-d60e-4e88-b1e2-bbaf1e391f92/?utm_source=claude_code) | 1000 environmental sounds × 4 audio→haptic algorithms, rated | check data release |
| Interhaptics | effect library / SDK | **not searched yet** |

Best fits: ObjectFolder (impact recipes per material), gait dataset (real footstep envelopes), HaTT/LMT (surface texture grains).

## 4. Per preset: what it should convey

| Preset | Path | Should convey | Physics target |
|---|---|---|---|
| step_grass | floor | step, soft ground | grip thump, almost no high part |
| step_gravel | floor + friction | step, loose surface | grip thump + irregular high grains (friction > 500 Hz → pads) |
| step_metal | held impact / floor | hard contact, ringing material | decaying sinusoid, high f, long decay |
| sword_swing | air | swing timing only | near nothing physically; keep weak [own idea] |
| parry_perfect | held impact, stiff–stiff | hard block, timing | very short strong transient, gain ∝ hit |
| hit_left | body impact | being hit, side | low thump on hit side, short |
| explosion | air + ground | blast, size, distance | near: hard onset + low body; far: pre-rumble → delayed thump |
| thunder | air | storm, distance | slow grip swell, delayed after flash; sources disagree on peak (§2) |
| ground_rumble | ground | quake, big thing moving | long low envelope on grip carrier |
| rain_light / rain_heavy | water | drops, intensity | 1–2 ms clicks + 20 ms 150–400 Hz ring, Poisson rate |
| boat | water + hull | sailing, sea state, speed | hum + slam transients on waves + slow swell envelope |
| swim | water | strokes | slow stroke envelope; no physics data found [own] |
| wind_sweep | air | gust, direction | slow low-passed noise envelope, moving L/R |
| machinery | structure | mechanism working | periodic impacts, structure-borne (grips) |
| climb_hang | held | grab | one soft grip thump |
| bow_release | held | string snap | sharp transient + short high decay |
| charge_weapon | held (tension) | build-up | rising intensity; pseudo-force idea in `LITERATURE.md` |
| projectile_r_to_l | held (hookshot) | chain out → hit | [own idea] chain-feed grains, then latch impact |
| electric_shock | — (not mechanical) | being shocked | game convention, no physics |
| ambience_room | air / water | place (sea, fire) | sea = slow swell, fire = sparse crackle grains |

Not used by WWHD: engine_idle_to_rev, latency_*, rain_light_fw.

**Review hints** (`bridge_map.tsv` links that don't match the path, not changed):
- `snd:enemy_heavy_step` → step_gravel: a heavy step is a floor thump, not friction crunch
- `snd:enemy_attack` → wind_sweep
- `snd:weapon_hit`, `snd:enemy_damage_die` → step_metal
- `act:slide` → rain_heavy

## 5. Synthesized signals: where they come from
Generators in `workstation/effects.py`; recipes first drafted in `HAPTIC_DESIGN.md` §3 (2026-11-15, own ideas) and by the SC session (2026-11-17).
"Review" = user verdict 2026-11-18 (`mods/wind-waker-hd/effects_review_notes.tsv`).

| Generator | What the code does | Reference | Used in (review) |
|---|---|---|---|
| `tone` (+ AM) | sine/saw carrier, optional slow AM | envelope-on-carrier: tactile vocoder lineage + [Marozeau 2026](https://consensus.app/papers/details/w:837dc81a-63e3-4d4c-b91b-693673254425/?utm_source=claude_code) (`LITERATURE.md`); low carrier per grip LDV peak 38–71 Hz (`RESEARCH.md` §10) | boat.2 45 Hz, swim.2 55 Hz, ground_rumble.2 40 Hz, machinery.2 80 Hz (**OK / very good**); charge_weapon.1 150–300 Hz (OK); engine_idle_to_rev.2 300–900 Hz (**only audible**) |
| short `tone` burst with a/d envelope | = exponentially decaying sinusoid | [Okamura 2001](https://consensus.app/papers/details/w:d86f52e1-3f30-403b-b66a-4b97d780501e/?utm_source=claude_code), [Wellman 1995](https://consensus.app/papers/details/w:df1a0a6e-aac9-4ca9-aee2-ccfcf7b7d3de/?utm_source=claude_code) | bow_release.2 80 Hz, parry_perfect.2 70 Hz, climb_hang 90 Hz (**OK**); step_metal.2 520 Hz (**hi freq annoying** → user: lower, "large metal plate") |
| `noise` | white noise → **one-pole** LP (6 dB/oct) → one-pole HP subtract → ×3 | standard filtered noise, no specific source [own]; physics fit: ground 20–90 Hz [Ekimov 2006](https://consensus.app/papers/details/w:c1646697-162b-49d4-8675-4067bde92946/?utm_source=claude_code) | ambience_room, charge_weapon.2, explosion.3, ground_rumble.1, projectile.1, rain_heavy.2, step_grass, wind_sweep (**all: hi freq annoying**, 2× "sounds like clipping") |
| `swell` | `tone` + `noise` mix, shaped by ADSR | [own]; physics fit thunder/blast §2 | explosion.2, hit_left.2, swim.1, thunder (**body good, hi freq annoying**) |
| `grains` | Poisson-timed 1–2 cycle bursts, random gain + position | granular / stochastic event synthesis: Cook PhISEM 1997 (from memory, verify); statistical rain sound [Liu 2019](https://consensus.app/papers/details/w:a1da7aae-adb3-420d-8c7b-ad84dfadfda4/?utm_source=claude_code); droplet physics [Mitchell 2019](https://consensus.app/papers/details/w:ad3ebf5d-381d-4314-a560-e24e44950a20/?utm_source=claude_code), [Kim 2026](https://consensus.app/papers/details/w:d8dc4f0a-dc53-4b0b-847d-1c187d31c0e6/?utm_source=claude_code) | rain_light (**love it**), rain_heavy.1 (**very nice**), step_gravel (OK) |
| `engine` | harmonic stack at firing freq `rpm/60 · cyl/2` (4-stroke) + roughness | engine-order acoustics (textbook, verify) [own recipe] | boat.1 (hi noise → cut), engine_idle_to_rev.1 (**too audible**) |
| `pulses` | on/off pulse train on a carrier, jitter | [own]; shock = convention, no physics | electric_shock 320 Hz (**more audible than felt → lower**), machinery.1 70 Hz (hi freq annoying) |
| `sweep` | exponential f0 → f1 | [own] (whoosh / charge) | sword_swing 300→120 Hz (a bit much high), projectile.2 260→140 Hz (OK) |
| firmware voices `strong` / `click` / `pulse` | SC firmware built-ins | own firmware RE (`SOURCES.md` #38) | parry, bow_release, hit_left (OK); explosion.1 (**weak**); latency_fw_click, rain_light_fw (**no effect as whole preset**: open bug) |

Envelopes (`a/d/s/r`): standard ADSR [own use].

## 6. Audibility: what to cut (user: "check RETSPL")
The SC radiates sound from the same vibration. Hearing threshold, free field (ISO 226:2003 T_f, basis of ISO 389-7 RETSPL;
values from FDIS draft [excerpt](https://www.scribd.com/document/343502144/Excerpt-ISO-FDIS-226-copy-pdf), verify):

| Hz | 20 | 31.5 | 40 | 63 | 100 | 125 | 250 | 500 | 1000 | 4000 |
|---|---|---|---|---|---|---|---|---|---|---|
| dB SPL | 78.5 | 59.5 | 51.1 | 37.5 | 26.5 | 22.1 | 11.4 | 4.4 | ~2 | ~−5 |

→ 250 Hz is heard ~26 dB more easily than 63 Hz; 1–4 kHz ~35–45 dB more.
A small vibrating surface also radiates more efficiently as frequency rises (textbook acoustics, verify) [own reasoning].
Touch is most sensitive ~160–250 Hz (`LITERATURE.md`), so the trade-off is: **grip content 30–120 Hz = felt, barely heard;
anything > ~300 Hz = mostly heard.** Noise layers leak kHz content because the one-pole LP only falls 6 dB/oct
(lp 60 Hz → only ~24 dB down at 1 kHz). Hypothesis: noise peaks (×3 gain) also hit the tanh limiter → "clipping" feel. Not measured yet.

## 7. Changes after review (2026-11-18)
Audit: `mods/wind-waker-hd/effects_audit.py` (offline, no device). ">300 Hz" = energy share above 300 Hz at output (dB, lower = less audible).

| Preset | Change | >300 Hz before → after (grips / pads) | peak into limiter before → after |
|---|---|---|---|
| all `noise` users | one-pole → Butterworth LP4 + HP2, same ×3 gain | e.g. ground_rumble −4.5/−7.1 → −49.5/−57.8; swim −7.6 → −46.1 | — |
| ambience_room, rain_heavy, swim, hit_left, step_grass | noise fix only | ambience −4.2 → −44.6; rain_heavy −5.3 → −10.5 (rest = liked 230 Hz grains) | — |
| boat | layer 1 `rough` 0 (white noise gone) | −10.6 → −102 | — |
| charge_weapon | layer 2 lp 60–200 → 50–120 | −3.1 → −39.4 (grips) | — |
| electric_shock | carrier 320 → 90 Hz, 11 ms on / 30 off, ramp 2 ms | −1.7/−1.1 → −16.5/−21.1 | — |
| engine_idle_to_rev | layer 2 dropped; rpm 800–4500, 2 harmonics | −6.0 → −29.3 | 1.08 → 0.51 |
| explosion | voice +6 dB; layer 3 lp 400 → 150, gain −4 | −3.0/−4.5 → −24.1/−24.7 | pads 2.44 → 1.41 (open) |
| ground_rumble | layer 1 −3 dB; new `ground_rumble_am25/75/100` (layer 2 AM depth) | see above | 1.24 → 0.35 |
| machinery | layer 1 ramp 4 ms, −4 dB; layer 2 `wander` 0.6 (varying intensity) | −16.1 → −32.1 | 1.50 → 0.55 |
| projectile_r_to_l | layer 1 lp 300 → 150, −11 dB | −2.0/−1.8 → −27.6/−22.5 | pads 6.53 → 1.30 |
| step_metal | layer 2 520 Hz → 110 Hz "large plate", decay 0.18 s | 0.0 → −29.5/−33.5 | — |
| sword_swing | sweep 300→120 → 220→140 Hz (pads) | −19.5 → −30.9 | — |
| thunder | initial 45 Hz bolt + random 45 Hz bolt grains (1.2/s) [own design] | −5.0 → −37.9 | — |
| wind_sweep | lp 80–260 → 60–150, −7 dB | −2.4/−3.4 → −32.7/−40.1 | 3.28/4.50 → 0.46/1.03 |
| GUI | `is_held`: rate-driven voice layers are held | rain_light_fw: ~1 → 14 clicks/s | — |

New generator options (opt-in, default = old behaviour): `pulses.ramp_ms`, `tone.wander` / `wander_hz`.

**Open (proposals, not done):**
- **EQ adds 2–9 dB of >300 Hz on grips** (LDV flat-velocity EQ boosts above the 38–71 Hz resonance): e.g. thunder −11.4 raw → −5.0 with EQ (before fix). Option: cap EQ boost above ~150 Hz on grips.
- **Limiter** `soft_clip` = tanh(1.5x)/tanh(1.5): bends every signal, not only peaks. Option: linear below ~0.7, soft knee above.
- explosion pads peak 1.41, projectile pads 1.30 (sweep layer, user OK) still touch the limiter.
- `latency_fw_click` "no effect": GUI sends identical 2 grip pulse reports for whole and layer play (dry check) → not a software bug; if still nothing on device, the 6 ms firmware grip pulse is too weak (hardware question). Round 2: it is a latency test, not an effect → hidden from review (`"review": false`).

## 8. Layer interaction, ducking, reference SFX (review round 2, 2026-11-18)

User: "layers cancel each other out … gating to lift out individual layers (bolt over background)".

**Why layers drown** [own analysis]: two layers at nearby frequencies on the same actuator *beat* at |f1−f2| (equal level → full cancellation each beat). Same-frequency stimuli also mask each other most [5]; a strong stimulus masks a following weak one, decaying with the gap [3][4] → a short gap after a bolt helps the sequence be felt.

**Measured** (`effects_audit.py --layers`: per-layer capture from one render, strongest actuator, pre-EQ):

| preset | before | after |
|---|---|---|
| swim | 50/55 Hz → 5 Hz beat, mix >3 dB below power sum in 14 % of 50 ms windows | one 65 Hz carrier, strokes duck the body: 0 % dips, layers add (ρ +0.38). Audit flags layer 1 "masked" (10 dB under the strokes while they overlap): intended (ducked), body is felt between strokes; if it disappears: raise its gain or reduce `depth_db` |
| thunder | bolt/swell 10 Hz beat, swell/grains 15 Hz beat at equal level | 60 ms gap, grains duck swell: 0 % dips |
| ground_rumble | dips 17 % (am 0.5) / 15 % (am25) / 11 % (am75) / 7 % (am100) | am 0.25 kept (user: most alive). Dips do *not* explain "less alive": higher AM depth lowers the tone's mean (am100 ≈ −6 dB) so the random noise layer dominates. `am_phase` exists, but a phase offset needs two periodic layers (layer 1 is noise). |
| machinery | layer 2 19 dB under layer 1 on grip_r ("masked") | unchanged (user OK) |

**Mixing tools** (engine, opt-in):
- Layer `duck` (sidechain inside an effect) and preset `priority` + `duck_others` (between effects, per actuator; ducker state outlives the keying effect for a clean release). Loudness-as-priority + ducking from game HDR audio [1][2]; detector = smoothed branching peak detector [6]; gain law + block-rate ramp own. Meta: prioritise, avoid long overlaps, short pauses make effects stand out [7]. GUI: Shift+Space plays on top (e.g. thunder_bolt over held thunder_ambient).
- `env.shape: "cos"` (raised-cosine fades), `["curve", [[t, v], …]]` param automation, `tone.am_phase`, swept `noise.hp`. [own]

**Reference SFX** (user-supplied samplefocus.com previews, local only, not in repo; `research/tools/ref_bands.py`, 7 bands, 10 ms RMS envelopes):
- Whooshes: most energy above 300 Hz; usable lows only in 2 of 7 (53 Hz, 124 Hz). Lows *swell* (≈ 100 ms rise) and peak ≈ 120 ms *after* the air part, flutter at ≈ 10–12 Hz, gone by ≈ 0.4 s; metallic ring = long 1–4 kHz tail (≈ 0.6 s). Spectral centroid rises then falls (e.g. 5.3 → 7.9 → 3.7 kHz) = pass-by, not a falling sweep.
- Swimming: 32–80 Hz band dominant 53–73 Hz (mostly 65); strokes 1.8–2.1 Hz in human freestyle (corr. 0.7 in one file) with ≈ 140 ms rise / 120 ms fall; splashes in 80–300 Hz ≈ 30 ms in / 30–50 ms out, ≥ 1 kHz swells ≈ 175–230 ms.
- → `sword_swing` = pad air band (hp/lp curves ≈ 90–200 Hz up/down) + 80→110→75 Hz grip swell 60 ms later with 11 Hz flutter; `sword_slash_metal` adds a 110 Hz grip ring; `swim` strokes ≈ 0.9 Hz (Link slower than a human crawl) + optional quiet 200 Hz splash grains. Air band first measured −23 dB >300 Hz (pads; round 1 sweep −30.9) → lowered to hp 85–110 / lp 130–160 Hz, −16 dB: −32.7 dB. `sword_swing_tone_soft` pads: raw −77 dB, out −31 dB >300 Hz = all audible content from the limiter (evidence for the limiter-knee proposal).

**Round 3 (review notes 2026-11-18 ~16:00):** `thunder_ambient` = thunder layer 2 swell held (−3 dB) + thunder layer 3 bolts with a narrow gain window (−10…−6 dB instead of −14…−2), swell ducked −4 dB by the bolts: grips −29.2 → −16.8 dB rms. `thunder_bolt` gap 60 → 35 ms. `sword_swing_tone_soft` + 11 Hz flutter (`sweep` now takes `am_hz`/`am_depth`). Carrier `phase` (0..1 cycle) on tone/pulses/swell/sweep for the GUI layer panel (tick/intensity live, delay/phase next play, "Write to preset"; `review_tuning.py`). Unchanged presets render bit-identical (audit diff vs 0b44167).

**Round 4 (limiter, EQ, mapping):** limiter = `dsp.knee_limit` (same small-signal gain as the old tanh, +4.4 dB; linear to output 0.8, tanh above): distortion gone below the knee, levels ±1 dB; >300 Hz out e.g. sword_swing_tone_soft −34 → −77 dB, charge_weapon pads −35 → −73 dB. Grip EQ capped above 150 Hz (no rise beyond its 150 Hz value): grips >300 Hz only −1…−3 dB more, most of it was the limiter. Pad peaks (explosion 1.41, projectile 1.30, bow/shock/wind_sweep_noise ≈ 1.0 into the limiter) come from < 140 Hz content on the pads: the pad EQ adds +6.1 dB makeup there, where the pads hardly move. Layer gain cuts traded 3.6 dB of grip body for little peak reduction (reverted); opt-in `eq_pad_low_cap_hz` (audit `--pad-cap 140`): explosion 1.41 → 1.07 but every preset −1…−3 dB on the pads → left off, user decision. `snd:JA_SE_OBJ_THUNDER_FAR` → thunder_bolt (once, 2.2 s; ducks rain). User tuned sword_swing/sword_slash_metal L1 +10 dB → pads >300 Hz −28 dB (round 1: −30.9).

[1] Frostbite, "How HDR audio makes Battlefield: Bad Company go boom" https://frostbite.com/frostbite/news/how-hdr-audio-makes-battlefield-bad-company-go-boom · slides https://www.slideshare.net/slideshow/adaptive-mixing-in-frostbite/3128152
[2] Audiokinetic, "Wwise HDR: overview and best practices" https://www.audiokinetic.com/en/blog/wwise-hdr-overview-and-best-practices-for-game-mixing
[3] Gescheider et al., vibrotactile forward masking, JASA 1989–1995 (abstracts only): https://acnpsearch.tweb-dev.unibo.it/singlejournalindex/13466655 , https://data.zhenzhi.com/details/1/993544470
[4] Makous & Gescheider, ASA 1994 (Pacinian vs non-Pacinian masking decay) https://auditory.org/asamtgs/asa94mit/2aBV/2aBV9.html
[5] "Mechanical vibration influences the perception of electrovibration" (masking strongest at equal frequency) https://www.ncbi.nlm.nih.gov/pmc/articles/PMC5852143/
[6] Giannoulis, Massberg, Reiss, "Digital Dynamic Range Compressor Design — A Tutorial and Analysis", JAES 60(6), 2012
[7] Meta haptics best practices https://developers.meta.com/horizon/design/haptics-best-practices/

## 9. Impact hits, floor, smoothing (round 5, 2026-11-18)
Sources checked (user links): Jellybit/DualSense-Haptic-Designer (MIT) = useful; prompt-to-touch (text → GPT-4o → AudioLDM2 audio, no license) = idea only; Zenodo 7796211 (WatchID, smartwatch accelerometer 50 Hz) = no; mshivam019/ww-ps5 (PS5 port of ZeldaWWHDRecomp, SDL rumble passthrough, MPL-2.0) = no new hooks; Chakraborty et al. 2025 [8] = floor-borne reference (user: floor shaking felt through a wall *is* vibrotactile).
- **`hits` generator** (formulas from Jellybit `dsp.ts` GrainVoice / `clips/model.ts`): exp. pitch drop per hit, noise click decaying 3× faster than the body, inharmonic partial (metal ×2.76, glass ×2.4), doublet (+0.18 s ×0.7), rate + jitter rhythm, amp 0.85–1. Own: partial on its own height (body grips, partial pads), raised-cosine partial attack (8 ms; 2 ms splattered >300 Hz).
- Jellybit's numbers are for a DualSense at 48 kHz: tap 230 Hz / 7 ms decay = −8 dB >300 Hz on our pads → `footsteps_run` uses 170→140 Hz / 12 ms (−21 dB). Metal partial 262 Hz: decay skirt + pad EQ → −10 dB; body 85 Hz → partial 235 Hz (−18 dB, ≈ −49 dBFS abs.).
- **floor** (own idea): structure-borne sources play on the grips; with distance (bridge gain 1→0.15) LP 250→70 Hz and attack 0→40 ms, on top of the gain. Basis: footstep floor vibration mostly 0–250 Hz [8]; high frequencies attenuate faster in structures (general wave damping, not measured here).
- **Ramps** (idea: Jellybit 10 ms param smoothing): position + layer gain ramp linearly per 10 ms block (paths, GUI mute/intensity).
- **Limiter meter** in the GUI (idea: Jellybit "Clips" marker): peak vs knee per actuator.
- Not taken: Jellybit's tanh-only output, its 28 Hz explosion floor (below the grips), prompt-to-touch audio generation.

[8] Chakraborty, Chandan, Anchal, Mukhopadhyay, Kar, "A Structural Vibration-based Dataset for Human Gait Recognition", Sci Data 12:1617 (2025), CC BY-NC-ND 4.0, https://pmc.ncbi.nlm.nih.gov/articles/PMC12501299/

## 10. Focus mixer, Meta guidelines, .haptic import (2026-11-20)
Owner in game (Mr. Mumu save): effects nice alone, but "crowded": they compete, the focus on what happens gets lost → focus mixer (owner's design, README "Ideas by the project owner" 5-9).
**Perception (why):**
- Touch fuses overlapping signals into one global event; feature-based selection fails for simultaneous / fast-alternating vibrations [9].
- No tactile subitising: counting simultaneous touches is slow and error-prone already from 2-3 (vision: up to 4) [10] → start with 2 effects at once.
- Gap detection ≈ 35 ms (250 Hz markers), minimum duration ≈ 30 ms, vibration needs 5-10× longer than hearing to reach full magnitude [11][12]; forward masking 100-200 ms [3][4] → whitespace 40-100 ms, blackout ≈ 0.1 s (tune). Masking strongest at equal frequency [5]; information transfer drops under masking (2.28 → 1.64 bit/cue) [13].
**Meta "Haptic Design Guidelines" (12/2023)** [14] (paraphrased, Oculus SDK License): less is more (best haptics are noticed when missing), limited information transfer, short haptic memory (A/B is hard → live switch), relate to action, play in sync (no added delay), prioritise in fast action games and avoid long overlaps, whitespace, softer sound = softer haptic, user control (mute / intensity), consistency. Templates: asset categories (direct / indirect interaction, cinematic immersion, music), event types (static / loop / dynamic), event frequency (showcase / high / med / low) separate from priority / hierarchy (rare damage beats a frequent looped gunshot).
**Implemented:**
- `bridge_map.tsv` columns `cat meta type freq prio` (proposal, owner reviews); `prio G` = hit on Link [owner].
- `workstation/mixer.py` FocusScheduler (engine `Settings.mix`, default off; bridge `--mix on|off`, `--slots N`, live `haptics_ctl.py mix on|off` / `slots N`, saved): N slots (2), ranking prio → rarer freq → newer; static that loses its slot is cut, loop / dynamic suspended (virtual voice) and back after whitespace 80 ms + fade-in 150 ms; G gates all others, then 100 ms blackout (no extra whitespace). New effects start at full level (play in sync).
- `.haptic` import (generator `haptic`, `workstation/haptic_clip.py`, ported from facebook/meta-haptics-sdk, MIT [15]): continuous sine (amp / freq breakpoint ramps, freq 0..1 → ACF range, ducked 0.5 during emphasis) + emphasis bursts (freq sets frequency + duration, sine→square crossfade), amp scale / freq shift; ACF grip = Meta Generic-Console-PCM (VCM f0 65 Hz) with 150 Hz cap, pad = own (120-260 Hz, triangle). Location stays in the preset layer (spec: decided at runtime). Design in Meta Haptics Studio (Windows / macOS, audition on Quest), play on the SC.
**Next (owner):** phase 3 = background / foreground steps (count + distance → gain / low-pass, progressive foreground filtering), GUI scene player; phase 4 = dynamic loudness (calm vs action). Later: hard band-pass / gating by event frequency, review priorities, N = 3, spatial lanes, Phanto `.haptic` references for effect lengths.

[9] Kuroki et al., "Touch Cannot Attentionally Select Signals Based on Feature Binding", IEEE ToH 2024
[10] Gallace, Tan, Spence, "Numerosity Judgments for Tactile Stimuli Distributed over the Body Surface", Perception 2006; Gallace et al., "Can Tactile Stimuli Be Subitised?", Perception 2008
[11] tactile gap detection ≈ 35 ms: https://core.ac.uk/download/78065129.pdf ; temporal integration (von Békésy 1959, cited there)
[12] "Vibrotactile stimulus duration threshold for perception of pulse to vibration transition", https://www.ncbi.nlm.nih.gov/pmc/articles/PMC11814341/
[13] Chase et al., "Information Transfer on the Wrist: Vibrotactile Signal Characteristics from Single to Multiple Tactors", ACM THRI 2026
[14] Glaser, Lazdins, Buettner, "Haptic Design Guidelines" (Meta, 12/14/2023), in https://github.com/oculus-samples/haptics-studio-examples
[15] facebook/meta-haptics-sdk (MIT), commit 80d053a7, `resources/haptic-file-spec.md`, `core/renderer_c/src/*_oscillator.c`, `resources/acf/`

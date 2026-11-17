# TODO (long term)

## 1. Does it matter? (test each, with workstation)
For each: research first (waveform shape, state of research, other implementations), then test.
- [ ] **Pad waveforms**: pad PCM vs pad parametric (click/tone) vs grips only
- [ ] **Layering**: PCM bed + firmware click/tone on same actuator (8 voice slots)
- [ ] **4-actuator distribution**: 2 vs 4 actuators, panning, phantom/funneling, sweeps pad → palm
- [ ] **Game events**: event-driven vs audio-driven, same scene, A/B
- [ ] **Direction of vibration**: normal vs tangential sensitivity (see `research/LITERATURE.md`). LDV: SC grip + pad mainly **up/down = tangential**
- [ ] **Latency**: parametric vs PCM, `0x44` pacing. PCM known (Haptictest): grips 27–29 ms, pads 91 ms (overruns) → recheck pads at 3906/s

## 1b. Objective measurement (proposal, not built)
- [ ] controller's own IMU as sensor: send → accel onset = latency, actuator mapping, **vibration axis per LRA** (normal vs tangential)
  - check: accel without Steam? ~500 Hz report rate → only < ~250 Hz usable
  - replaces most y/n prompts in `measure`

## 1a. Hardware checks left (rest answered by Haptictest, see `devices/steam-controller-2026/RESEARCH.md` §11)
- [x] ~~pad PCM overruns at 3906/s~~ dropped 2026-11-17: no decision depends on it; real games will show it. No repeat tests of Haptictest results
- [ ] (low) µ-law formats (only s16 tested; matters for Puck/BT bandwidth)
- [x] push-selector probe on hardware (`measure probe`): works, detected **stock fw** (Steam reflashed, 2026-11-17) → mono pad PCM. Staying on stock for now
- [x] `0x83` side map: all 6 codes confirmed by feel (2026-11-17)
- [ ] (optional) layering (PCM + fw voice), fw-tone latency (PCM latency known: grips 27–29 ms, pads 91 ms); `0x81` unclear, `0x82` = stop all
- [ ] (later, with Quest) Puck / BT, Steam running in parallel

## 1c. LDV follow-ups (`measurements/ldv/LDV_EQ.md`)
- [ ] perceptual EQ target (threshold curve: Morioka & Griffin handles, Verrillo). source it
- [ ] fw gain > 0 dB (up to +24): distortion
- [ ] ring-down per actuator (raw `.pvd`) → click design
- [ ] pad PCM at 3906 Hz pacing → overruns gone?
- [ ] right-side actuators

## 2. Signal design
- [ ] envelope-on-carrier (vocoder style): carrier freq vs actuator resonance (90 / 160 / 250 Hz)
- [ ] click shapes: overdrive + brake vs fw click
- [ ] textures: noise + spectral model (Romano 2011 style)
- [ ] pulling illusion: asymmetric vibration → pseudo-force (bow draw, trigger tension)
- [ ] **speech vocoder**: speech → felt, not heard (headphone play). Fletcher tactile vocoder as base

## 3. Platforms
- [ ] Steam Controller 2026 (first)
- [ ] **Quest 3**: standalone runtime, SC via BT/Puck → e.g. Zelda Wind Waker with haptics
  - note (sc-quest3, 2026-11-17): their app is read-only (report `0x45`) and releases BLE during games; in WW, SDL owns the link → Quest haptics via SDL rumble / the game. See `~/Documents/Projects/sc-quest3/INPUT.md`
- [ ] Steam Deck
- [ ] DualSense (reference / comparison)

## 4. Game integration
- [x] Wind Waker event tap → `mods/wind-waker-hd/bridge.py` (UDP 47800 → `HapticEngine.play`, map `bridge_map.tsv`), branch `wwhd-event-tap`, **separate chat** owns it
- [x] per-play gain `play(..., gain=)` + presets sword_swing, ground_rumble, boat, climb_hang, swim (main @f625141)
- [ ] **NEXT** WWHD session: merge main, add 5 map rows, distance gain `clamp(500/max(d,500), 0.15, 1)` → then play WW and judge the feel
- [ ] still no preset: enemy_attack, hookshot_grapple, door_gate
- [ ] bridge: virtual DualSense → SC (sc2ds idea, own impl.)
- [ ] trigger haptics (bow, charge) via decomp/mod hooks

## 5. Repo
- [ ] license choice

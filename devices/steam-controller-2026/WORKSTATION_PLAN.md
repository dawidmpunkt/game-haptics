# Haptics Workstation: plan (approved 2026-11-15, prototype built → `workstation/`)

Goal: a local tool to design, layer, position and *feel* effects on all 4 actuators
live, measure the hardware, and save effects as presets that later mods/daemon reuse.

## Reuse check
- **Syntacts** (mahilab, Pezent et al., IEEE ToH 2021, MIT per McGill registry,
  verify LICENSE): an audio-driven multi-actuator haptics toolkit with a cue library
  (oscillators, envelopes, sequences) and a **spatializer**. It is a good model for
  our signal/cue data model. Its output is audio interfaces, not HID, so we reuse ideas
  and maybe its cue concepts, not its runtime. A deeper code read costs a lot of tokens,
  so ask first.
- AHAP / Lofelt `.haptic`: data-model inspiration (transient + continuous +
  parameter curves).
- LiveHaptics (MIT): µ-law encoder, packet pacing, gap concealment, re-arm
  sequence. May be reused with a source comment + CREDITS entry.
- sc2ds, PadForge, Fancy Haptics: **ideas only**.

## Stack
Python 3 + numpy + PySide6 + `hidapi` (hidraw backend), in a **toolbox or venv**
(host has no numpy; Fedora Atomic). The streaming thread is isolated; pacing via
`0x44` feedback or a deeper queue, since 3.875 ms Python pacing is jittery. A C
helper is possible later.

## Modules (`workstation/`)
1. `device.py`: hidraw open/close, report builders 0x80–0x89, **the only place
   that translates the 4 actuator orderings**, `0x44` reader, periodic `0x86`
   re-arm, stop-all on exit/crash.
2. `engine.py`: per-actuator mixer at 8 kHz (grips) / 4 kHz (pads), µ-law/s16
   encoding, limiter. It also dispatches transients to firmware voices (click/tone/pulse)
   so they **layer** on PCM.
3. `spatial.py`: (x, y) position → 4 gains (energy-preserving bilinear), path
   curves over time (sweeps, moving phantoms). Pads band-limited ≤2 kHz.
4. `effects/`: generators (grains, noise textures, harmonic engine, swells,
   pulse trains, sweeps) + JSON presets seeded from `/research/HAPTIC_DESIGN.md` §3.
5. `gui.py`: your 4-point layout (L/R grip, L/R pad) with live meters, a
   draggable position puck, sliders, preset load/save, trigger-pull binding
   (bow draw / charge) from controller input.
6. `measure.py`: latency test (parametric vs PCM, shallow vs deep queue; mic or
   felt-tap method), frequency sweep + subjective rating table.

## Test order (each step reported before the next)
1. hidraw access to `28de:1302/1303/1304` (udev rule check, no sudo without asking)
2. `0x83` tone on each actuator separately → confirm the mapping table
3. Grip PCM (`0x86` + `0x88`)
4. **Pad PCM** via `0x87`/`0x89` target 3/4/5 (firmware says possible)
5. Layering PCM + firmware click on the same actuator
6. Latency measurement
7. Coexistence with Steam running
Close Fancy Haptics during tests (it competes for the device). Kill test
processes by exact PID.

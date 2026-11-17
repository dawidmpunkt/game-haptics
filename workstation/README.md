# workstation

Design, layer, position, feel effects. Steam Controller 2026 first.

## Setup
```
toolbox create -i registry.fedoraproject.org/fedora-toolbox:42 haptics
toolbox run -c haptics sudo dnf install -y python3-numpy python3-pyside6 python3-pytest
```
hidraw access: Steam's `60-steam-input.rules` (uaccess for 28de). Close Steam Input / Fancy Haptics if device busy.

## Run (from repo root)
```
toolbox run -c haptics python3 -m workstation.gui          # controller
toolbox run -c haptics python3 -m workstation.gui --dry    # no controller
toolbox run -c haptics python3 -m workstation.measure list
toolbox run -c haptics python3 -m pytest -q
```

## Hardware test order (`measure`)
`list` → `probe` → `sweep` → `grippcm` → `padpcm` → `layer` → `latency`. Play only; `--ask` = prompt for what was felt (`layer`, `latency` need it). `map` confirmed 2026-11-17 (all 6 `0x83` codes). Log → `measure_log.jsonl`.

## Parts
| File | What |
|---|---|
| `sc2026.py` | reports 0x80–0x89, 0x44, **all actuator orderings**, hidraw, dry sink |
| `engine.py` | mixer, paced streams (grips 0x88, pads 0x89/0x87), fw voices, A/B toggles |
| `effects.py` | generators: tone, noise, grains, swell, engine, pulses, sweep. JSON presets |
| `spatial.py` | (x, y) → 4 gains, keyframe paths |
| `eq.py` | LDV EQ: PEQ fit, level-matched chain, pad clock resampler |
| `gui.py` | 4-actuator field, drag position, drive slider, preset editor |
| `measure.py` | hardware tests |
| `presets/` | effect catalog |

## Model
- x: −1 L … +1 R. y: 0 palm (grip) … 1 thumb (pad).
- param `["drive", lo, hi]` = live game state (rain, RPM, charge).
- layer `voice` = firmware click/pulse/tone/sweep, layered on PCM.
- links: usb grips 8k/pads 4k µ-law · puck 4k/2k · bt 1k/no pad PCM.
- **pad clock ×0.9766** (LDV): pad PCM paced + resampled at 3906 Hz, pad tone freqs sent ÷0.9766.
- **EQ** (`measurements/ldv/LDV_EQ.md`): 8 peaking filters per actuator fitted to the cut-only LDV curve.
  - depth 0–100 % (default 50). 100 % = flat velocity = grip rumble band −24 dB. Not a feel target.
  - makeup = −mean EQ over flat band (signal level, not felt level → A/B match is rough).
  - fw tones/sweeps: gain from the fw curve at the tone frequency.
- grip content: 35–95 Hz body. pad content ≥ 140 Hz (below = harmonics only).
- **push selector ≠ 0x86 target** (stock fw: 4 = right grip, 5 = both pads). Startup probe → `sink.pr_fixed`.
  Patched fw: per-pad PCM. Stock: pads mono via selector 5. `measure probe` / `measure reboot`.

## Not yet verified on hardware
pad PCM at 3906/s pacing (overruns gone?), µ-law formats (Haptictest used s16 only), push-selector probe, EQ by feel, fw-tone latency, Steam coexistence, trigger binding, BT rate (default 1 kHz).
Flags if first run fails: `--grip-rate`, `--pad-rate`, `--pad64`, `--dev`.

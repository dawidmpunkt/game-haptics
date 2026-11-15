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
`list` → `map` → `sweep` → `grippcm` → `padpcm` → `layer` → `latency`. Answers → `measure_log.jsonl`.

## Parts
| File | What |
|---|---|
| `sc2026.py` | reports 0x80–0x89, 0x44, **all actuator orderings**, hidraw, dry sink |
| `engine.py` | mixer, paced streams (grips 0x88, pads 0x89/0x87), fw voices, A/B toggles |
| `effects.py` | generators: tone, noise, grains, swell, engine, pulses, sweep. JSON presets |
| `spatial.py` | (x, y) → 4 gains, keyframe paths |
| `gui.py` | 4-actuator field, drag position, drive slider, preset editor |
| `measure.py` | hardware tests |
| `presets/` | effect catalog |

## Model
- x: −1 L … +1 R. y: 0 palm (grip) … 1 thumb (pad).
- param `["drive", lo, hi]` = live game state (rain, RPM, charge).
- layer `voice` = firmware click/pulse/tone/sweep, layered on PCM.
- links: usb grips 8k/pads 4k µ-law · puck 4k/2k · bt 4k/no pad PCM.

## Not yet verified on hardware
pad PCM path, 0x89 target enum, latency, Steam coexistence, trigger binding, BT rate (default 1 kHz).
Flags if first run fails: `--grip-rate`, `--pad-rate`, `--pad64`, `--dev`.

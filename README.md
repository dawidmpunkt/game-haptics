# game-haptics

High-fidelity, layered, spatial haptics for games.
Device-independent research + tools. First device: Steam Controller (2026). Most open platform.

## Idea
3 layers, mixed per game:
1. designed event effects (parry, hit, weapon)
2. generated textures from game state (rain, RPM, surface)
3. optional quiet audio bed

Effects get a position across actuators (pad → palm sweeps, directional hits).

## Layout
| Path | What |
|---|---|
| `REFERENCES.md` | existing implementations, mods, inspiration |
| `TODO.md` | long-term plan |
| `TO_READ.md` | short reading list |
| `TO_DOWNLOAD.md` | sources that need manual download |
| `APPROACHES.md` | architecture options |
| `research/` | design notes, literature, sources |
| `devices/steam-controller-2026/` | protocol, firmware facts, workstation plan |
| `workstation/` | effect workstation (Python, toolbox `haptics`) |
| `mods/` | per-game mods (later) |
| `CREDITS.md` | reused third-party code |

## Status
Research + workstation prototype.

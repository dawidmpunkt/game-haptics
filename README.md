# game-haptics

High-fidelity, layered, spatial haptics for games.
Device-independent research + tools. First device: Steam Controller (2026). Most open platform.

## Idea
3 layers, mixed per game:
1. designed event effects (parry, hit, weapon)
2. generated textures from game state (rain, RPM, surface)
3. optional quiet audio bed

Effects get a position across actuators (pad → palm sweeps, directional hits).

## Ideas by the project owner
Ideas that came from the owner (Claude's own proposals are marked "[own idea]" in the docs).
1. **Project:** high-fidelity, spatial game haptics on the Steam Controller (2026) via the firmware PCM path instead of Steam Input rumble; LDV measurements of the actuators as the basis.
2. **Vibrotactile includes structure-borne vibration:** "the floor shakes, you touch a wall, you feel it" → preset `floor` mode.
3. **Inaudible haptics:** no audio from the actuators ("check RETSPL"); variants with everything on the grips.
4. **Footsteps per step**, following the actual running speed; **different effects per surface** (sand, shallow water, grass, stone, wood).
5. **Gating to lift layers out** (bolt over background) → **focus mixer:** effects like instruments in a symphony; foreground / background by priority (Link's action > enemies > ambience > running); pauses ("whitespace") between effects; filtering that grows with the number and distance of other events.
6. **At most 2 effects at once** (try 3 later); a higher priority cuts lower ones; ambience fades back after a short pause; ambient haptics for immersion while the player rests.
7. **"Flashbang" gate:** when Link is hit, everything else stops; the hit plays, then a short perceptual blackout.
8. **Dynamic loudness:** calm situations softer, action situations with full dynamics.
9. **Categories + Meta concepts:** events grouped (player / enemy / ambient …), priority / hierarchy and event types (static / loop / dynamic) adopted from Meta's haptic design guidelines; hard band-pass / gating by event frequency as an experiment.
10. **Haptics intensity slider** in the VR menu.
11. **Tooling:** design effects in Meta Haptics Studio and import `.haptic` (port only the relevant renderer parts); GUI scene player for mixing.
12. **Method:** in-game feel of reviewed effects is the reference, new designs as A/B variants; research and reuse before reinventing; live tuning in the GUI; reference SFX supplied for analysis; boat haptics only while actually sailing.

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

# Wind Waker HD – game-event tap (plan)

Scope: get events + their data out of the game. Effects, voice slots, output to the controller → other chat.
Status 2026-11-17: **S1 done** (`catalog/`): 897 SE ids, 589 SE call sites (63 % id resolved), 45 vib call sites, 76 vib patterns (CS/MS/CQ/MQ). 
**S2 phase A done** (2026-11-17): `wwhd-recomp-mods` branch `haptics-events` (local, not pushed), `WWHD_HAPTIC_LOG=<path>` → TSV; `catalog/import_log.py <tsv> <run>` → `event`, view `v_se`. Smoke run (title screen, 100 s): 4262 events, 0 duplicates, 96 % named. Loops (seStartLevel) arrive every step via wrapper `025E1A40` → core: no extra hook needed. Build: toolbox `fedora-toolbox-42`, GEN_DIR = main `build/gen`. 
**S2 phase B done** (2026-11-17): `tools/recomp/hooks_haptics.txt` (StartShock, StartQuake, StartQuakeCustom, StopQuake, mDoAud_seDeleteObject), views `v_vib`, `v_se_stop`. Needs recomp → worktree `build/gen`. Smoke (title, 150 s): stable; seDeleteObject = bursts at scene change (~400/step), not per frame. Rumble not triggered on title screen → verify in S3. 
**S3 done statically** (2026-11-17, no play-through needed): `catalog/EVENTS.md`, `event_table.tsv` (897 ids → 34 classes, 275 yes / 200 maybe / 422 no, body/world), `vib_table.tsv` (45 rumble sites). 
**Direction + live output done** (2026-11-17): `rel` = position relative to the camera (x right, y up, z ahead) from `mDoAud_getCameraInfo`; `WWHD_HAPTIC_UDP=127.0.0.1:47800` → one JSON line per event; receiver/example `catalog/haptic_listen.py` (joins class from `event_table.tsv`). Smoke: 1797 live = file log, directions smooth; only the first 2 title steps have no valid camera yet. Windows: UDP off (todo Winsock). Open: which host talks to the SC (PC vs Quest BLE) → other chat/user.

## Prior work (searched 2026-11-15, don't redo)
- No haptics mod for WW or any Wii U/Wii/GC/N64/Switch game. Nexus/GameBanana/bHaptics: nothing.
- Upstream `ZeldaWWHDRecomp/ZeldaWWHDRecomp` (MPL-2.0): rumble passthrough only. Issue #286: HD haptics "not planned".
- Others: Dusklight, Zelda64Recomp, SoH = plain SDL rumble. Dolphin: buggy rumble. yuzu: HD Rumble → DualSense.

## Facts (decomp, local)
**Addresses: decomp_eu comments = EU build. Hooks need canonical (USA): map with `tools/recomp/builds.py` (`by_name('EU').canon_code(a)`).**
Decomp: `Games-flat-to-Stereo/research/wwhd-recomp-mods/.claude/worktrees/wwhd-stereo-phase1/android/build-decomp-eu/game/decomp/decomp_eu` (CC0)
| What | Where |
|---|---|
| every sound goes through `JAIZelBasic::seStart(id,pos,info,reverb,pitch,volume,pan,dolby,flag)` (decomp order) | `0201EBA0`, already hooked (`tools/recomp/hooks.txt`, true60 de-dup) |
| `mDoAud_seStart` variants | canonical hooks: `025E1988` `19CC` `1A04` `1A40` (loops) `1A7C` `1AA4` |
| variants | seStart (one-shot), seStartLevel (loop, every frame), seStartMapInfo (ground), seStartSwordCut, seStartSystem (UI), seDeleteObject (stop) |
| 897 named `JA_SE_*` ids | group by prefix (ATM_, LK_, OBJ_…), speech separately |
| own rumble: `dVibration_c::StartShock/StartQuake` | canonical `025CB374` / `025CB408` (custom `4E0`, stop `610`); 46 caller files |
| `MS_patt[26]`/`MQ_patt[12]` = on/off 32-bit masks + length | info = pattern no. + caller only |
| `coord` arg | camera shake only, not a source position |
| recomp rumble | `runtime/src/rumble.{h,cpp}`: `host_level()` squashes to one float |

## Steps
| Step | What | Output |
|---|---|---|
| S1 static catalog | SE ids/names/groups · call sites (actor → SE, variant) · vib call sites → pattern | SQLite: se, se_callsite, vib_callsite, vib_pattern |
| S2 runtime tap | hook seStart, seStartLevel, seDeleteObject, StartShock/Quake · ring buffer + writer thread · `WWHD_HAPTIC_LOG=<path>` | event log |
| S3 record + analyze | sailing, Forsaken Fortress, dungeon, rain, combat → import into DB → user sorts groups (haptics yes/no) | DB + sort table |
| S4 deep, no sound (todo) | dCcS hits (arrows), damage, ground material (dBgS), weather (d_kankyo), boat speed | more event kinds |
| todo | Quest port (when other chat's software exists) · PR upstream | |

## S4 input: sword hits (from VR session, 2026-11-15)
Source: VR-WakerHD `runtime/src/vr/vr_game.cpp` header. GPL-3.0+ → **info only, no code**. Layouts come from the CC0 decomp. Addresses are USA; for EU, map via `tools/recomp/builds/eu.json`. Struct offsets are the same in every build.
| What | Where (`daPy_lk_c`) |
|---|---|
| sword attack capsules `dCcD_Cps mAtCps[3]` | `+0x7B1C`, 0x138 each |
| swing active / hit landed / hit actor | per capsule: mSPrm `+0x00` bit0 / mRPrm `+0x04` bit0 / mHitObj `+0x08` |
| hit vec / capsule start,end | `+0x7C` / `+0x118` (+0, +0xC) |
| sword tip, root, prev tip, prev root | `+0x3E4`, `+0x72CC`, `+0x72D8`, `+0x72E4` |
| when to read | after `dCcS::Move` (scene draw, after all actor execute) |
| hook candidate | `daPy_lk_c::jointCB1` `02403150` (USA) |
| still to read | VR-WakerHD `vr_bow.h`, `vr_sword.h`, `vr_swing.h`, `vr_baton.h` |

## Event format (interface to other chat)
`t, frame, kind, id, name, group, pos, listener, volume, pitch, pan, info, actor, extra`

## Where
- hooks: branch `haptics-events`, worktree of `wwhd-recomp-mods`, `runtime/src/haptics/` (MPL only on changed files)
- catalog/importer/DB: here (`mods/wind-waker-hd/`)

## Test
- unit: log writer, loop start/end detection (style of `rumble_test.cpp`)
- run: log not empty, all ids in S1 catalog. Close game by PID.

## Own ideas
- runtime records only; grouping/analysis offline (Python)
- SE durations from sound archive (JAudio), not measured
- prefix grouping before hand sorting

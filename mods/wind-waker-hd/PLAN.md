# Wind Waker HD – game-event tap (plan)

Scope: get events + their data out of the game. Effects, voice slots, output to the controller → other chat.
**Read first:** `EVENT_CHAIN.md` (event model: Link / Enemy / Environment, sources, hook order).

## Status 2026-11-18
| Step | State | Where / result |
|---|---|---|
| S1 static catalog | done | `catalog/build_catalog.py` → `catalog.sqlite`: 897 SE ids, 589 SE call sites, 45 rumble sites, 76 rumble patterns |
| S2 runtime tap (sounds, rumble, sound stop) | done | `WWHD_HAPTIC_LOG=<tsv>`; hooks in `interp.cpp` + `tools/recomp/hooks_haptics.txt`; title smoke runs stable, 0 duplicates |
| Direction + live output | done | `rel` = camera-relative (x right, y up, z ahead); `WWHD_HAPTIC_UDP=127.0.0.1:47800` JSON lines; receiver `catalog/haptic_listen.py` |
| S3 event table (static, no play-through) | done | `catalog/EVENTS.md`, `event_table.tsv` (34 classes), `vib_table.tsv`, `actors.py` (actor names from decomp headers) |
| Event model | done | `EVENT_CHAIN.md` |
| Hook L (Link actions) | done (title smoke, file + UDP) | `commonProcInit` canonical `023DFDD8` (EU `023DFDDC`) → kind 30 `proc`/`prev`/pos; names + groups `catalog/link_procs.py` → `link_proc.tsv` (218 ids, 18 groups); view `v_link_action` (duration = until next change); listener prints `LINK <group> <name>` |
| Camera tap fix | done | `hook_025E1B44` stores the private listener copies (`kFixInterpEye/Mtx`) after the swap = what the sound engine reads (hint from VR session) |
| Ladder capture (run `ladder2`) | done | `LADDER_DOWN_START` / `LADDER_UP_END` on/off; **`LADDER_MOVE` once per rung** (~37.5 units, ~0.55 s) → rung rhythm comes from hook L alone, y gives up/down. New Link actor after loading = first `prev` 0 again. No rolls captured yet |
| Seen in that run | open | after loading, logic ran ~14.5 steps/s at 29 swaps/s (title: ~29 steps/s) → half speed? not caused by the tap (check: same run without `WWHD_HAPTIC_*`); `DEMO_TOOL` 165 s after loading (menu?) |
| Bridge events → SC | done | `bridge.py`: UDP event → `snd:<NAME>`/`snd:<class>`/`act:<NAME>`/`act:<group>`/`vib:*` (static decomp tables) → workstation **haptic effect preset** (no audio) → `HapticEngine` on `/dev/hidraw7`. `bridge_map.tsv` links **all** haptic events (88d2f01); held Link-action effects end at the next action; `-` = no effect; distance gain `clamp(500/max(d,500),0.15,1)` (SC session). `test_bridge.py` 14 passed (toolbox `haptics`); `--probe <preset>` 0 errors. main merged (SC session's 5 presets + per-play gain). Not at the same time as `measure padpcm`; Steam also holds the device |
| Effects review sheet | done | https://claude.ai/artifact/Q2ZzMZv4xmS2YFuizix6Cy — refreshed 2026-11-18 (round 4): 78 rows = per effect a whole-effect row + its layer rows, review + notes from the GUI notes file, "Should convey" column (VIBRATION_SOURCES.md §4). Source of truth = GUI + `effects_review_notes.tsv`; the sheet is a snapshot (rebuild rows: `review_sheet_rows.py out.json` → write A2:M via Claude Docs `writeCells`, node e7ed213a-f505) |
| Effect review GUI | done | `effect_review_gui.py` (PySide6, workstation engine + `effects_review.tsv`): effect/layer tree, info panel, Space play / L layer solo / Esc release / Shift+Esc hard stop / R repeat; Review + notes → `effects_review_notes.tsv`. Run: `toolbox run -c haptics python3 mods/wind-waker-hd/effect_review_gui.py [--dry]`. Dry check: one-shot ends, held ends on Esc, notes saved, 0 errors. Note: firmware-voice layers have no `dur` → engine keeps them until release (GUI releases one-shots after the last voice; bridge via `hold_s`) |
| Vibration physics research | done | `research/VIBRATION_SOURCES.md`: source → path → body model, impact/floor/air/water physics mapped to SC bands (grips ~32–280 Hz, pads ~140–420 Hz), datasets + licenses, per-preset "should convey" table + bridge_map review hints. Proposed next: show "should convey" in review GUI/TSV/sheet (waits for yes) |
| User effect review | done | `effects_review_notes.tsv` (54 entries, 2026-11-18). Main finding: audible high frequencies (noise one-pole leak, EQ boost, limiter clipping) |
| Review fixes 1–4 | done | offline audit `effects_audit.py` before/after; noise → Butterworth; 14 presets reworked + `ground_rumble_am25/75/100`; `pulses.ramp_ms`, `tone.wander`; GUI `is_held` fix (rain_light_fw). Details + numbers: `research/VIBRATION_SOURCES.md` §7. Tests 32 passed |
| Review round 2 (layers, ducking, ref SFX) | done | `effects_audit.py --layers` (beat/dip/masking); engine: layer `duck`, preset `priority`+`duck_others`, `env.shape cos`, `curve` params, `tone.am_phase`, swept noise hp; GUI Shift+Space play-on-top; reference SFX band analysis (`research/tools/ref_bands.py`); swim, thunder(+_bolt/_ambient), sword_swing(+_tone_soft, sword_slash_metal), wind_sweep(+_noise), ground_rumble am 0.25; rain_light_fw/latency_fw_click hidden. `VIBRATION_SOURCES.md` §8. Tests 38 passed |
| Review round 3 (GUI layer panel) | done | `effect_review_gui.py` layer panel: tick (live mute), intensity −20…+10 dB (live), delay 0–200 ms, carrier phase, AM phase (next play; Repeat loops), tuning line in the effect note, "Write to preset" (`review_tuning.py`, `test_review_tuning.py`); engine `phase` param, sweep AM; thunder_ambient rebuilt, thunder_bolt gap 35 ms, sword_swing_tone_soft flutter. Tests 43 passed |
| Round 4: limiter, EQ, mapping, sheet | done | `dsp.knee_limit` (Settings.limiter_knee 0.8; 0 = old tanh), grip EQ cap 150 Hz, opt-in pad low cap (off; data §8); thunder_far → thunder_bolt; review sheet refreshed (78 rows: effect + layer rows, notes from the GUI, "Should convey" column). Tests 45 passed |
| Direction for external sources | done | bridge no longer overrides layer positions (old `pos_override` pinned every layer of every bridge-played effect to one point: no pads→palms motion, one height, hit_left centred). Now: world sounds set `EffectInst.pan` = L/R balance on top of the preset's layers (grains + firmware voices too), `--pan-law equal_power` (+3 dB near side) | `constant_sum` (no boost) — for the VR menu later; presets with `"directional": "sweep"` (wind_sweep, wind_sweep_noise) are mirrored for sources on the right and centred ahead/behind (|pan| < 0.3); no front/back, no live update (fixed at start; user OK). `bridge_map.tsv` y = optional height override, cleared except act:slide. `--dedupe on|direction|off` (default direction: two explosions L+R both play; off = every repeat), `--dedupe-ms`. `--probe` honours `--dry`. Dry replay: explosion L/ahead/R balance + body path kept, wind mirrored/centred, dedupe 1/2/3 plays. Tests 50 passed |
| Boat only while sailing | done | user: constant boat event (class snd:boat held = pirate ship / Beedle cruise loops). Now only own-ship sounds JA_SE_SHIP_GO_NORMAL / WAVE_L / WAVE_S -> boat, gated on Link action group boat (ONBOARD in bridge.py), one shared held effect, released when Link leaves the group; rest of the class -> none. bridge --log FILE (events + names) to check which sounds play while stopped vs sailing. Tests 51 passed |
| Round 5: impact hits, floor, ramps | done | `hits` gen (pitch drop, click+body, partial on pads/grips, doublet, rhythm), presets step_*_hit, step_metal_hit(_grip), sword_slash_metal_clang(_grip), heartbeat(_loop), footsteps_run, stomp_floor (`"floor"`); map: enemy_heavy_step → stomp_floor, ALMOST_DIE_ALERM_1-3 → heartbeat; GUI dist chooser + limiter line. VIBRATION_SOURCES.md §9 |
| **Next** | user | see **Resume** below |
| Then | todo | collision hook (C) → animation sounds + actor/size (A) → damage reaction (D), boat (B), environment (K) |
| Later | todo | `EVENTS.md` v2 (per event: hook address + data field), enemy `CV_` roars → yes, stairs (derived), rumble verified in real play, Windows UDP (Winsock), Quest |

## Resume (2026-11-18 evening)
Plan-first rule: restate this list after compaction, then wait for the user.
1. **In-game test** (user plays). Game: `cd ~/Documents/Projects/Games-flat-to-Stereo/research/wwhd-recomp-mods/.claude/worktrees/haptics-events/build/linux && WWHD_HAPTIC_UDP=127.0.0.1:47800 ./wwhd` (binary current, host libs OK, `save/` empty). Bridge: `cd ~/Documents/Projects/game-haptics-wwhd-event-tap && toolbox run -c haptics python3 mods/wind-waker-hd/bridge.py -v --log ~/wwhd_events.jsonl` (+ `--pad-eq-cap`, `--pan-law constant_sum`, `--dedupe off|on` to compare).
2. **Boat "sailing" check:** user sits in the boat (sail down), then sails, says "check" → read `~/wwhd_events.jsonl`: does `JA_SE_SHIP_GO_NORMAL` / `WAVE_*` also come while standing still? If yes: gate on sail state (`JA_SE_SHIP_SAIL_OUT` / `SAIL_IN`) or Link proc `SHIP_STEER` vs `SHIP_READY`. Also `act:boat` → step_grass tick on every boat action: keep?
3. **Open decisions:** pad EQ low cap on/off (toggle: bridge `--pad-eq-cap`, GUI checkbox; −2.8 dB at 60 Hz on pads); VR menu later: **haptics intensity slider** (user 2026-11-18, must have) — backend done 2026-11-19: engine `Settings.intensity` 0..1 (linear amplitude, block ramp, 0 = silent incl. firmware voices), bridge control message `{"cmd":"haptics","intensity":x | "step":±0.1}` on the event port, `--intensity`, saved in `~/.config/wwhd-haptics.json`; stand-in `haptics_ctl.py 0.6|+|-`. The VR menu only has to send that UDP message, pan law / dedupe / pad cap.
4. **Review:** all effects and layers rated (rain_light L1, step_gravel L1 OK 17:21; sword_swing_tone_soft = Remove → hidden).
4a. **Footsteps per step** (2026-11-18): log showed no Link sounds at all: animation-frame sounds (footsteps, rolls, enemy steps) go `JAIZelAnime::startAnimSound` → `startSoundActor`, never `seStart`. Hook 0201B71C = kind 7 (id, info = ground type `mMapInfo`, pos) in game repo 7d5f0f72 (local), bridge `SOUND_KINDS = (0, 7)`. Map: LK_FT_WALK → step_wood_hit, LK_WALK_HEAVY → step_thump_hit. Next: in-game run → check log (every step? `info` per surface → per-surface hits?). Note: enemy animation sounds now arrive too (enemy_heavy_step → stomp_floor etc.).
4a2. **Steps per ground type: done, user "feels good"** (map `snd:<NAME>@<ground>`; 21 sand, 22 water, 2 stone, 11 wood, 3/1 grass, 13 = ?).
4a3. **Hooks C + K (2026-11-19, game repo local, not yet tested in game):** C = `cc_at_check` 025192A8 (post-hook) → kind 8 (`snd`, `damage`, `dead`, `type`, `angle`, `by_link`, `on_link`, pos = target); map `hit:link` → step_thump_hit, `hit:link_kill` → hit_kill (new), gain × (0.6 + 0.2·damage). K = poll of `g_env_light` (10475A68: wind vec +0x9FC, power +0xA18, rain count +0xA40) every 15 steps → kind 40 (`wind`, `rain`, rel = where the wind blows to), on change / every 150 steps; bridge `ENV_KEYS`: rain rows drive = rain/250 (assumed max), wind rows drive = power + L/R from the direction, live. Check in game: kind 8 values plausible (damage per sword hit, dead on kill), kind 40 rain/wind ranges (RAIN_MAX). B (boat state) + D (damage reaction) later.
4b. **Review round 5** (new presets above; GUI "dist" box for floor/distance).
5. **SC session not told** (not running). Paste there: "Shared workstation changes on branch wwhd-event-tap: limiter now `knee_limit` (linear to 0.8, same small-signal gain; `limiter_knee=0` = old tanh); grip EQ capped above 150 Hz; opt-in `eq_pad_low_cap_hz`; new layer/preset options `duck`, `priority`/`duck_others`, `env.shape cos`, `curve` params, `phase`/`am_phase`, sweep AM, swept noise hp, `EffectInst.pan` + `balance()` (equal_power/constant_sum), `\"directional\": \"sweep\"`; new `hits` generator (pitch drop, click+body, partial with own height, doublet, rate/jitter), preset `\"floor\"` (grips + distance low-pass/soft attack), per-block gain/position ramps (output of moving presets changes slightly), `engine.limiter_peaks()`, `Settings.intensity` (0..1 user level, block ramp, 0 = silent incl. voices), `EffectInst.drive` (per-effect drive override); presets reworked. Details: research/VIBRATION_SOURCES.md §7–§9."
6. Then: hooks C/A/D/B/K (table above).

**Rules (user):** no tests without a concrete open question; never ask the user to play/feel unless output is verified and it answers something new.
**Open decisions (user):** push `haptics-events` to `asadsi/wwhd-recomp-mods`? Which host drives the SC (PC vs Quest BLE; asked by sc-quest3 session) → effects chat.

## Code / build
| What | Where |
|---|---|
| runtime hooks | `wwhd-recomp-mods` worktree `.claude/worktrees/haptics-events`, branch `haptics-events` (local, **not pushed**): `runtime/src/mods/haptic_tap.{h,cpp}`, `runtime/src/interp.cpp`, `tools/recomp/hooks_haptics.txt`, test `runtime/tools/haptic_tap_test.cpp` |
| catalog / analysis | `game-haptics` worktree `~/Documents/Projects/game-haptics-wwhd-event-tap`, branch `wwhd-event-tap` (pushed): `mods/wind-waker-hd/catalog/` |
| build | `toolbox run -c fedora-toolbox-42`; new hooks → `python3 tools/recomp/recomp.py <dump>/code/cking.rpx build/gen` (worktree's own gen), then `ninja -C build/linux wwhd haptic_tap_test` |
| run | `build/linux`: `game` symlink to dump, `save` = copy of main saves; stop test runs with `timeout` / exact PID |
| known | `mod_manager_test` link error is pre-existing on `mods`; it stops ninja before `wwhd` links → build `ninja -C build/linux wwhd` alone. New hook = also declare `f_<ADDR>_orig` at the top of `interp.cpp` |
| VR mod | `wind-waker-quest3-vr-mod` session (branch `vr-waker`): own commits hook none of our addresses; base already hooks `0201EBA0`/`025E1B44` → tap chained inside those (no second hooks) |

## Facts (decomp, local)
**Addresses: decomp_eu comments = EU build. Hooks need canonical (USA): `tools/recomp/builds.py` (`by_name('EU').canon_code(a)`).**
Decomp: `Games-flat-to-Stereo/research/wwhd-recomp-mods/.claude/worktrees/wwhd-stereo-phase1/android/build-decomp-eu/game/decomp/decomp_eu` (CC0)
| What | Where |
|---|---|
| every sound: `JAIZelBasic::seStart(id,pos,info,reverb,pitch,volume,pan,dolby,flag)` | `0201EBA0` (same in EU/USA), hooked; loops re-sent every step via `025E1A40` |
| `mDoAud_*` wrappers | canonical `025E1988` `19CC` `1A04` `1A40` `1A7C` `1AA4` |
| rumble `dVibrationState_c` | canonical StartShock `025CB374`, StartQuake `408`, custom `4E0`, StopQuake `610` |
| sound stop `mDoAud_seDeleteObject` | canonical `025E1B34` |
| camera / listener `mDoAud_getCameraInfo(eye, viewMtx)` | canonical `025E1B44` (hooked, pointers read at event time) |
| actor base `fopAc_ac_c` | `current` +0x314 (pos), `scale` +0x330, `speed` +0x33C, `eyePos` +0x37C; `mProcName` +0x08 |
| sound pos pointer → actor | most callers pass `&eyePos` / `&current.pos` → actor = ptr − 0x37C / −0x314 (own idea, to verify) |
| shared systems | collision `d_cc_uty` (hit SE `mSe` +0x1C), `c_damagereaction.cpp`, `JAIZelAnime::startAnimSound` |

## S4 input: sword hits (from VR session, 2026-11-15)
Source: VR-WakerHD `runtime/src/vr/vr_game.cpp` header. GPL-3.0+ → **info only, no code**. Addresses USA (canonical). Offsets build-independent.
| What | Where (`daPy_lk_c`) |
|---|---|
| sword attack capsules `dCcD_Cps mAtCps[3]` | `+0x7B1C`, 0x138 each |
| swing active / hit landed / hit actor | per capsule: mSPrm `+0x00` bit0 / mRPrm `+0x04` bit0 / mHitObj `+0x08` |
| hit vec / capsule start,end | `+0x7C` / `+0x118` (+0, +0xC) |
| sword tip, root, prev tip, prev root | `+0x3E4`, `+0x72CC`, `+0x72D8`, `+0x72E4` |
| when to read | after `dCcS::Move` (scene draw, after all actor execute) |
| hook candidate | `daPy_lk_c::jointCB1` `02403150` (USA) |
| still to read | VR-WakerHD `vr_bow.h`, `vr_sword.h`, `vr_swing.h`, `vr_baton.h` |

## Live event format (UDP JSON, one line per event)
`t, step, kind (0 sound, 10 shock, 11 quake, 12 quake custom, 13 stop quake, 20 sound stop, 30 Link action), id, pitch, vol, pan, info, flag | pattern, flags | proc, prev (first event: prev 0 = not yet set), pos, rel, link, caller` — class/name joined on the receiver from `event_table.tsv`.

## Prior work (searched 2026-11-15/17, don't redo)
- No haptics mod for WW or any Wii U/Wii/GC/N64/Switch game. Upstream recomp issue #286: HD haptics "not planned".
- Industry: hand-mapped hooks (bHaptics mods), audio-to-haptics (Razer Sensa), per-sound-event authoring (FMOD/Wwise + Meta Haptics Studio). We = per-event, retrofitted.

## Own ideas
- runtime records only; analysis offline (Python/SQLite)
- camera-relative direction from the sound engine's listener
- system hooks before per-actor hooks before sounds; sound tap = fallback for the long tail
- actor from the sound's position pointer; stairs as derived event

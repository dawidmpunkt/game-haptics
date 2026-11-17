# Research notes — Steam Controller (2026) haptics

Researched 2026-11-15. Sources: see `/research/SOURCES.md` (numbers in [brackets]).
Confidence markers: **(verified)** = read on primary page; **(single tester)** = one
person's hardware measurements; **(summary)** = from search/AI summary, re-check.

---

## 1. Hardware

- 4 LRA actuators: 2 in the trackpads ("HD tactile"), 2 high-output in the grips
  ("HD rumble", complex waveforms) [1][2].
- Released 2026-05-04. Connections: USB cable (PID `28de:1302`), Bluetooth LE
  (`1303`), "Puck" wireless dongle (`1304`) [6].
- Since a May 2026 Steam Beta, triggers and Grip Sense activators pulse the
  *rumble* (grip) haptics instead of the touchpad haptics [16] (summary).
- **LDV-measured (§10):** grip LRA peak 38–71 Hz, trackpad 263 Hz, both vibrate mainly **up/down (tangential)**.

## 2. Low-level protocol (HID output reports)

From RenHDrum issue #5 (single tester, Windows, one unit, Nov 2026) [6] and
LiveHaptics source/README (MIT) [5]:

| Report | Function | Actuators |
|---|---|---|
| `0x80` | Rumble (left speed→left grip, right→right). SDL/kernel re-send every ~40 ms | grips |
| `0x81` | Pulse. **Sides 0/1 swapped** (0 = right pad) | pads + grips |
| `0x82` | cmd 1 = tick, 2 = click (3,4,5,7 no effect) | pads only |
| `0x83` | Tone (≈+6 dB). Mic bands 160–170, 260–270, 500–540 Hz (superseded by LDV, §10) | pads + grips |
| `0x84` | Log sweep (gain, duration_ms, start_hz, end_hz) | pads + grips |
| `0x85` | Built-in scripts (IDs 1,2 confirmed) | ? |
| `0x86` | **PCM mode** `[op, channel, format]`, op 1 = off / 2 = on | grips |
| `0x88` | **PCM data**, 64 bytes: byte1 = sample count, slot A @2 (left grip), slot B @33 (right grip) | grips |

Side codes (0-based): 0 L-pad, 1 R-pad, 2 both pads, 3 L-grip, 4 R-grip.
SDL 3.4.8 has different names for some reports (it calls 0x85 LOG_SWEEP and 0x86 HAPTIC_SCRIPT, and has no 0x84/0x88). Trust the hardware measurements.

**PCM formats** (`0x86` format byte): 0 = 16-bit 8 kHz (15 samples/side/report),
8 = µ-law 8 kHz, 9 = µ-law 4 kHz, 10 = µ-law 2 kHz, 11 = µ-law 1 kHz
(31 samples/side/report).

**Key facts for design:**
- ~~Trackpads never play PCM.~~ **Corrected (see §7, firmware):** the RenHDrum
  tester used `0x88`, which only feeds the grips. The firmware has a host-PCM voice
  on **all 4 channels**. Trackpads take ≤4 kHz streams via `0x87`/`0x89` with a TP
  target. This still needs a hardware test.
- True **stereo PCM** L/R grip is possible.
- Link bandwidth: USB ≈500 reports/s (µ-law 8 kHz OK; 16-bit 8 kHz per tester
  does *not* fit, though LiveHaptics README claims 16-bit 8 kHz on USB, so this is a conflict to test).
  Dongle ≈250 reports/s → µ-law 4 kHz. BT on Windows 4 kHz; **LiveHaptics uses
  1 kHz on Linux BT**. Firmware rejects 16-bit over wireless [5].
- Latency send→felt ≈ 80–100 ms (≈80 ms device pre-buffer). This is a lot for
  impacts. Need to test whether smaller pre-buffer is possible.
- Clock drift ≈30 ppm: drop ~1 report per 25–30k, or skip silence.
- Re-send `0x86` every ~3 s → survives dongle power cycles, suspend. Steam
  opening/closing caused only a brief dropout.
- EQ by feel vs DualSense (grips): 40–500 Hz ≈ −5 dB, 800 Hz ≈ −15 dB more;
  amplitude compression at high levels.

## 3. Where the haptics gap actually is

Root cause: there is **no path from game-authored haptic content to the SC's
PCM grips**. It breaks at every layer:

1. **Game content.** PS5 ports author HD haptics as **audio waveforms** for the
   DualSense voice coils. On PC the DualSense shows up as a USB audio device with
   4 channels: ch 1/2 = speaker/headphone, **ch 3/4 = left/right haptic
   actuators** [8][9]. Games output haptics only when they detect a *wired*
   DualSense (Sony PC SDK / libScePad). Bluetooth haptics need DSX's virtual
   DualSense (paid DSX+) [7]. Non-PS ports just send 2-motor rumble.
2. **Steam Input API.** Haptic functions (**verified verbatim** from Steamworks.NET
   `isteaminput.cs`, MIT. Doc comments say Steam "will translate these commands
   into haptic pulses for Steam Controllers"):
   - `TriggerVibration(handle, L, R)`: plain rumble, converted to haptics on SC/Deck.
   - `TriggerVibrationExtended(...)`: adds Xbox impulse triggers.
   - `TriggerSimpleHapticEvent(handle, location, intensity, gainDB, otherIntensity, otherGainDB)`: one pulse.
   - `Legacy_TriggerHapticPulse` / `Legacy_TriggerRepeatedHapticPulse`: trackpad pulses (≤65 ms).
   - `SetDualSenseTriggerEffect`: DualSense triggers only.
   → **No waveform / PCM / audio-haptics API for developers.** Even a willing
   developer cannot ship DualSense-level haptics for the SC through Steamworks.
3. **Steam Input translation.** Steam does not forward a game's DualSense haptic
   audio to other controllers. Games that only see the SC as an emulated Xbox
   pad send 2-value rumble → converted grip rumble.
4. **SDL3.** Triton driver implements only `0x80` rumble. Maintainer (Nov 2026):
   *"no plans to support trackpad haptics on the new Steam Controller in the SDL
   API"*. He suggested a separate library [11][12]. A rumble fix also exists [13].
5. **Linux kernel.** `hid-steam` gets SC 2026 support in **Linux 7.3** (we are on
   7.2) with haptic rumble via FF [14][15]. A trackpad force-feedback API is in
   discussion (lwn.net/Articles/1034290).

Bottom line: the hardware can do stereo waveform haptics. What's missing is software
plumbing: (a) a *mature* bridge for existing DualSense content (**update §8:
sc2ds already does this on Linux as an unstable PoC**) and (b) a way for mods to
emit rich, spatial effects (still missing).

## 4. Existing projects (closest to our goal)

| Project | What | License | Notes |
|---|---|---|---|
| **LiveHaptics** (FamBoy32-dev) [5] | Real-time system audio → grip PCM. C++, Win (WASAPI) + **Linux (PulseAudio monitor, Qt5/CLI, udev rule)** | **MIT** | Gain, bass shelf, soft-knee limiter, decimation, µ-law. Best protocol reference |
| **SteamHapticsPlayer / TritonLib** (Pixel1011) [17] | Plays audio files on SC 2026 | check | Origin of the HID command discovery |
| **RenHDrum** (trzz1214) [6] | Haptics tool; v0.4.0 experimental grip support | check | Issue #5 = best protocol measurements |
| **Steamless XB-PS-NS** (david419kr) [18] | SC 2026 as virtual Xbox/DS4/**DualSense**/Switch Pro; **best-effort DualSense haptics → pad pulses + rumble**; Switch HD Rumble translation | MIT (+ VIIPER GPLv3) | Windows only, does **not** use the PCM path |
| **sc26re** (mwdmwd) [19] | Firmware RE + reimplementation (PWM/I2S haptics backends) | check | Deep hardware info |
| **SteamControllerBridge / SteamPadBridge** [20][21] | SC → ViGEm Xbox/DS4 with rumble passthrough | check | Windows, ViGEm can't do DualSense |
| **steam-puck-bridge** (konikvranik) [22] | Linux userspace driver, uinput Xbox pad | check | Linux reference |

## 5. Mods that add/improve haptics in games

**DualSense-feature mods (mostly adaptive triggers, often need paid DSX):**
- 7 Days to Die: full DualSense overhaul, replaces rumble with **audio-driven
  haptics** [23]. This is the only one found that does real haptics.
- Cyberpunk 2077: triggers for 40+ weapons + vehicles [24].
- RDR2, Control, GTA IV, Tomb Raider trilogy, RE4 remake / RE Requiem (Nexus).
  These are trigger-focused and rely on DSX. Beware a stolen/malicious RE Requiem copy [25].

**Event-driven haptics mods (best blueprint for our own mods):**
- **floh-bhaptics** (Florian Fahrenberger): dozens of games (Pistol Whip, Until You Fall,
  Arken Age, Vertigo 2, Bonelab/OWO …). MelonLoader (Unity) mods that
  **hook game events** (shoot, reload, damage, low-health heartbeat) and send
  named patterns to the bHaptics Player. Source on GitHub [26].
- **Intiface Game Haptics Router**: injects into the game (EasyHook) and
  intercepts **XInput rumble**, then reroutes it to other devices. Windows only [27].

**References for target games:** PCGamingWiki "List of games that support HD
haptic feedback" [3] lists the PS ports whose haptic audio a bridge could reuse.

## 6. Haptics-design background (for "gradients")
- The 4 actuators lie roughly on a line (L-pad, L-grip, R-grip, R-pad), so
  **amplitude panning** across them can create *phantom* sensations between
  actuators (the "funneling"/phantom tactile illusion; e.g. Israr & Poupyrev,
  *Tactile Brush*, CHI 2011). Not yet researched in depth. Worth a literature
  pass before designing the effect engine.
- Constraint: pads can't do PCM, so a "gradient" across all 4 must mix PCM
  (grips) with parametric tone/pulse (pads).

---

# Round 2 (2026-11-15, second pass)

## 7. Firmware facts (from our own decompilation)
Source: `~/Documents/Projects/Steam Controller/analysis/HAPTICS_ENGINE.md` (own
disassembly, build 0x69B8A395) and `sc2-research/docs/HAPTICS.md` (cross-ref of
iczero/steam-controller-stuff + sc26re).

| ch | actuator | peripheral | sample rate | format | usable bandwidth |
|---|---|---|---|---|---|
| 0/1 | trackpad L/R | **PWM0** | 4000 Hz | u8 | ≤ 2 kHz |
| 2/3 | grip L/R ("INT") | **I2S → ext. amp** | 8000 Hz | s16 | ≤ 4 kHz |

- **8 voice slots per channel, one per type, summed in firmware** (then clamp ±1):
  0 tick (fixed 70-sample wave), 1 click (93 samples), 2 pulse train, 3 tone + LFO,
  4 rumble, 5 log sweep, **6 host PCM stream**, 7 PCM clip from flash.
  → Different types **layer** on one actuator: PCM bed + tone + click together.
  The same type replaces itself. *This is the key primitive for an effect engine.*
- Gain is int8 dB, clamped −23…+24 dB, per command.
- Stream reports: `0x86` configure (target 0 INT_L, 1 INT_R, 2 INT_BOTH, 3 TP_L,
  4 TP_R, 5 TP_BOTH; format = enc*4 + rate, enc 0 s16 / 1 s8 / 2 µ-law, rate
  8/4/2/1 kHz). 8 kHz formats are rejected on trackpads.
  `0x87` push FULL (target + ≤62 B), `0x88` push INT_2CH (grips L/R 31 B each),
  `0x89` push PARTIAL (len, target, data).
- **Flow control:** input report `0x44 [actuator, status]` (bit0 overrun, 1 stopped,
  2 need data, 3 enough, 4 cfg invalid, 5 cfg ok, 6 cfg busy). Could replace the
  blind pacing + 80 ms pre-buffer that LiveHaptics/sc2ds use. Latency reduction is untested.
- **Four different actuator orderings**. Translate only in the device layer:

| value | fw channel idx | 0x86 target / 0x44 actuator | 0x83/0x84/0x85 side | 0x81 side | 0x82 side |
|---|---|---|---|---|---|
| 0 | TP_L | INT_L (grip) | TP_L | **TP_R** | TP_L |
| 1 | TP_R | INT_R | TP_R | **TP_L** | TP_R |
| 2 | INT_L | INT_BOTH | TP_BOTH | TP_BOTH | TP_BOTH |
| 3 | INT_R | TP_L | INT_L | INT_L | – |
| 4 | – | TP_R | INT_R | INT_R | – |
| 5 | – | TP_BOTH | INT_BOTH | INT_BOTH | – |
| 6/7 | – | – | =2 / =4 | – | – |
(`0x88` slot A = INT_L, slot B = INT_R. `0x80` has explicit L/R grip fields.)
- Built-in scripts 1–16 (startup jingles, sweeps, Wilhelm scream as µ-law clip).
- Open: can trackpad PCM run *simultaneously* with grip PCM, and over which links?
  (Bandwidth: 2× 8 kHz µ-law grips + 2× 4 kHz pads ≈ 24 kB/s over USB ≈ 390 reports/s,
  tight but maybe OK. Puck/BT need lower pad rates.)

## 8. How other projects implement it

### Steam Controller side
| Project | Source of haptics | DSP | Actuators | License |
|---|---|---|---|---|
| **LiveHaptics** (re-read in depth) | System loopback (WASAPI / Pulse monitor) | one-pole 150 Hz "bass boost", 2× biquad AA @3.9 kHz, boxcar decimation, stereo-linked peak envelope (instant attack, ~32 ms release), gain-limit to 26000, piecewise knee, gap concealment, clock recovery (target 8-packet queue) | grips (arms 2+5) via 0x88 | MIT |
| **PadForge** docs | its own mixer (48 kHz) | 4th-order Butterworth LP (default 250 Hz, 60–1000), sinc resample to 8 kHz, 40 ms pending cap, arm only while content (2 s hangover); swipe → synthetic 160 Hz decaying sine | grips PCM, 0x83 tone lane on BT (no PCM on BT) | not stated |
| **sc2ds** (ga2mer) | **Emulates a DualSense (HID + 4-ch USB audio) over usbip on Linux**. Proton games send *native* DualSense haptics | rear ch LP 100 Hz per side + front-right HP 750 Hz mixed to both; Speex 48k→4k; µ-law; 7.75 ms packets; DualSense rumble → 0x80 | grips | **none stated (don't copy code)** |
| **SDL** commit bc0cbbd (7 Nov 2026) | – | passthrough of raw 0x81–0x85 reports via `SDL_SendJoystickEffect` + trigger-click buttons | pads + grips (parametric only, no PCM) | zlib |
| **Steamless XB-PS-NS** | virtual DualSense on Windows | DualSense haptics → pad pulses + rumble | | MIT (+GPLv3 VIIPER) |

**sc2ds is the proof of concept for approach B on Linux/Proton.** Native DualSense
haptics from PS ports already reach the SC grips. It is unstable, tested in only 1 game, and has
no license. Write our own from the idea.

### DualSense side
- **DS5Dongle-Studio** (MIT, RP2350 dongle firmware): native 4-ch passthrough +
  "auto-haptics" from loopback audio: **bass envelope amplitude-modulates a 90 Hz
  carrier**, noise gate, selectable crossover (6/12/24 dB/oct), transient-detected
  "effect leak", rumble rendered as 60 Hz (heavy) / 160 Hz (light) sines added
  after the limiter. Modes Off/Mix/Replace.
- **sendement/dualsense-haptics** (MIT, Linux, PySide6): USB → PCM to rear
  channels (gain-staged, band-limited); BT → band-split envelope followers
  (attack/release, gamma contrast, noise gate) → FF_RUMBLE; per-app capture; presets.
- **DSX** (Paliverse): GitHub version abandoned. The Steam version does virtual DualSense +
  BT audio/haptics (paid add-on). Trigger mods talk to it via UDP/text file.
- **Nexus "site/2570"** and the 6 game mods: blocked (403) → `/TO_DOWNLOAD.md`.

### Fancy Haptics (Steam app 5086120, closed source, overview only, no code used)
"His Fanciness", free, released 2026-09-04, Linux native + Windows; Python/Qt
(PySide6, numpy/scipy, soundfile, ffmpeg, Opus) per the install folder.
Features (store page + pinned forum post):
- Desktop-audio → haptics on SC 2026 (also DualSense/Edge, Deck, Xbox, 8BitDo).
- Modes: **Vibrate / Balanced / Sound**. Presets: **Immersion / Flat / Vocal**.
- Sliders: Rumble / Bass / Body / Voice / Treble (5-band EQ in Advanced).
- **"Pick one app to feel"**: per-application capture.
- Startup tunes (WAV/MP3/OGG/FLAC/MIDI), profiles, controller priority.
- DualSense: L2/R2 trigger rumble driven by the beat.
- Keeps native trackpad click working while running.
- No spatial features, no game-event integration.
Ideas worth taking (ideas, not code): per-app capture; perceptual band sliders
named by *feel* (Body/Voice) instead of Hz; Vibrate vs Sound mode split (felt
vs audible playback); preserving the native pad click.

## 9. What none of them do (our niche)
- No project uses the **trackpad PCM** path or layers firmware voices on top of PCM.
- No **spatial/panning** across 4 actuators.
- No **semantic/event-driven** content for the SC. Everything is "pipe the audio
  through". Only bHaptics-style mods (vests) do event-driven work.
- No use of `0x44` flow control for low latency.

# Round 3 (2026-11-17)

## 10. LDV measurements
Details, EQ curves, THD: `measurements/ldv/LDV_EQ.md`. Raw data: `~/Documents/Projects/Haptictest/`.
- Grip LRA: peak 38 Hz (−18) → 71 Hz (0 dB). Main axis Y (up/down). Clean ~32–280 Hz up to 0 dBFS.
- Trackpad: resonance 263 Hz, usable ~140–420 Hz, axis Y (up/down), < 1 % THD at resonance at 0 dB.
  Below ~140 Hz output is mostly harmonics → don't drive pads there.
- **Pad clock ≈ 3906 Hz** (×0.9766, PCM and fw tones). Grips exact. → pace pad PCM at 3906/s; likely cause of overruns.
- PCM dBFS = fw tone dB (≤ 0.1 dB).
- Untested: fw gain > 0 dB (up to +24), right side, ring-down.

## 11. Haptictest findings (2026-10-01/02, Bazzite + laptop)
Source: `~/Documents/Claude/Haptictest/` (`CLAUDE.md` §6/§10, `issue_tp_right_push.md`, `sc2_play.py`).
- **Push selector (`0x87`/`0x89`) ≠ `0x86` target.** Stock fw: 0 grip L, 1 ignored, 2 grips, 3 pad L, **4 grip R**, 5 both pads, 0x80 grips. No right-pad-only push.
  - Fw disassembly (build `0x69B8A395`, handler `0x22000`; same in `0x6A628345`) + `0x44` tests.
  - Selector 5 also feeds pad L if pad L was streamed since boot.
  - **Dawid's controller runs patched fw** (`IBEX_FW_6A628345_tpright.fw`): push = `0x86` table. Steam may reflash stock. → workstation probes at start.
- **Stopped streams stay configured**; later samples restart them. Only reboot clears: feature report `[0x01, 0x95]` (not `0x90` = updater).
- `identify`: all 4 targets accepted. `0x83` side 1 = right pad only (felt).
- 16-bit PCM: `0x86` param 0 = 8 kHz, 1 = 4 kHz. `0x88`: 15 s16 samples per grip (slots at byte 2 / 33). `0x89`: 30 s16 samples.
- **Pad overruns**: ~1 / 90 ms on both pads, none on grips → pad clock 3906 Hz (§10).
- **Latency (mic sweep IR)**: grips 27–29 ms, pads 91 ms (with overruns).
- Mic levels 170 Hz: int-left linear (±1.6 dB), int-right compresses −9.8 dB at 0 dBFS (mic, maybe mounting).

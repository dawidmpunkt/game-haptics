# Approaches & roadmap (draft, nothing decided)

Items marked **[own idea]** are mine and not taken from an existing project.

## A. Haptics daemon (foundation for everything else) **[own idea, builds on LiveHaptics protocol]**
A small Linux userspace service that owns the SC hidraw device and exposes a
local API (Unix socket / UDP) with:
- PCM streams per grip (µ-law, rate chosen by transport), with drift handling
  and periodic `0x86` re-arm (from RenHDrum #5 findings).
- Parametric pad effects (pulse/tick/click/tone/sweep, `0x81–0x84`).
- A tiny effect language: `effect(name, waveform|params, position -1..+1, gain)`
  → panning across L-pad / L-grip / R-grip / R-pad ("gradients").
- Mixer: multiple sources (game mod, audio bridge, rumble) summed + limiter.
Open question: does it coexist with Steam Input holding the device? LiveHaptics
says yes on Linux. Also: our kernel 7.2 has no hid-steam SC2026 driver, and 7.3 adds one (check
for hidraw conflicts).

## B. DualSense-haptics bridge (reuse existing PS-port content)
Make games think a wired DualSense is attached and capture haptic channels 3/4 →
resample to 8/4 kHz → EQ for LRA resonance → grip PCM.
- Windows precedent: DSX virtual DualSense; Steamless (pulses only).
- Linux/Proton precedent: **sc2ds** (ga2mer) already emulates a DualSense (HID +
  4-ch USB audio) via **usbip** and forwards to the grips. No license → ideas only.
  Alternative **[own idea]**: uhid virtual DualSense + PipeWire virtual 4-ch
  sink named like the DualSense audio device (no usbip). Main risk: how each game under
  Wine locates the controller's audio endpoint (Wine devs noted it varies) [8].
- Downsampling loses >4 kHz content, which is fine. LRAs mostly respond in the 40–540 Hz range.

## C. Audio-reactive (no per-game work)
LiveHaptics-style, improved **[own ideas]**:
- Capture **only the game's PipeWire stream** (not music/voice chat).
- Transient detection + band split: low band → grips PCM; sharp transients →
  pad clicks; stereo/pan of the sound → actuator position.
- Per-game profiles (gain, bands, ducking of music/ambience).

## D. Event-driven per-game mods (highest fidelity, most work)
floh-bhaptics model: hook game events, play authored effects via daemon (A).
Mod frameworks by engine: MelonLoader/BepInEx (Unity), UE4SS (Unreal),
REFramework (RE Engine), Cyber Engine Tweaks/RED4ext (Cyberpunk), ScriptHookV
(GTA V/RDR2 equivalents), SKSE (Bethesda).
Example: rain = stochastic sparse grain clicks, density ∝ rain intensity,
spread across pads + grips. Surface textures = grip PCM noise filtered by speed.

## E. Rumble upgrade (cheap, broad)
Intercept XInput/SDL rumble (Proton: Wine xinput / SDL layer) and replace
2-value rumble with shaped waveforms (e.g. map low motor → 60 Hz, high motor → 170 Hz resonance).

## Suggested next steps
1. Get a probe running on this machine: hidraw access + udev rule, send `0x83`
   tone / `0x86`+`0x88` PCM over USB, Puck, BT. Confirm Linux rates and latency.
2. Try LiveHaptics on Linux as a baseline for how it feels.
3. Read PCGamingWiki HD-haptics list and pick 1–2 owned games for approach B or D.
4. Short literature pass on phantom tactile sensations / LRA rendering.

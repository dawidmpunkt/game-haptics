# References: implementations, mods, inspiration

License column: what we may do. `ideas` = no/unclear license, no code reuse.

## DualSense: how games do it
| What | Notes |
|---|---|
| [Returnal (Housemarque)](https://blog.playstation.com/2021/05/13/how-housemarque-created-returnals-immersive-dualsense-controller-effects/) | haptics from each weapon's sound file; rain on hands; charge-up ends in haptic pulse |
| [Devs on DualSense implementations](https://blog.playstation.com/2021/05/13/devs-reveal-their-upcoming-dualsense-wireless-controller-implementations/) | overview, several studios |
| [Spider-Man 2, GDC 2024](https://schedule.gdconf.com/session/audio-summit-haptic-design-and-implementation-of-marvels-spider-man-2/901630) | haptics designed with audio, Wwise + Sony's Seismix synth |
| [Returnal audio (A Sound Effect)](https://www.asoundeffect.com/?p=557190) | audio team, haptics workflow |
| PC: DualSense = 4-ch USB audio, ch 3/4 = actuators ([wine-devel](https://www.winehq.org/pipermail/wine-devel/2022-July/222742.html), [gist](https://gist.github.com/DJm00n/f5e3062d54cc675827e5578f904efe0d)) | wired only, BT needs DSX |
| [PCGamingWiki: HD haptics games](https://www.pcgamingwiki.com/wiki/List_of_games_that_support_HD_haptic_feedback) | target list |

## DualSense tools
| Project | What | License |
|---|---|---|
| [DS5Dongle-Studio](https://github.com/artzox/DS5Dongle-Studio) | dongle fw. bass envelope → 90 Hz carrier, transient "effect leak", rumble → 60/160 Hz | MIT |
| [dualsense-haptics](https://github.com/sendement/dualsense-haptics) | Linux. audio → rear ch (USB), band envelopes → rumble (BT), per-app | MIT |
| [DSX / DualSenseX](https://github.com/Paliverse/DualSenseX) | virtual DualSense, BT haptics (paid), trigger API for mods | ideas |

## Steam Controller 2026
| Project | What | License |
|---|---|---|
| [LiveHaptics](https://github.com/FamBoy32-dev/steam-controller-live-haptics) | system audio → grip PCM. Linux + Win | MIT |
| [sc2ds](https://github.com/ga2mer/sc2ds) | SC as virtual DualSense (usbip), native PS haptics → grips. Linux/Proton | ideas |
| [PadForge docs](https://padforge.org/docs/reference/steam-controller-haptics-internals/) | PCM sink, LP 250 Hz, tone lane on BT | ideas |
| [Steamless XB-PS-NS](https://github.com/david419kr/steamless-controller-XB-PS-NS) | virtual DualSense on Win, haptics → pulses | MIT (+GPLv3 VIIPER) |
| [RenHDrum #5](https://github.com/trzz1214/RenHDrum/issues/5) | protocol measurements | – |
| [SteamHapticsPlayer](https://github.com/Pixel1011/SteamHapticsPlayer) | audio files on SC | check |
| [steam-controller-stuff](https://github.com/iczero/steam-controller-stuff) | protocol RE, Wireshark dissector | check |
| [sc26re](https://github.com/mwdmwd/sc26re) | fw reimplementation | check |
| [SDL commit bc0cbbd](https://discourse.libsdl.org/t/sdl-hidapi-expose-steam-controller-trigger-clicks-and-haptics/69799) | raw 0x81–0x85 passthrough | zlib |
| [Fancy Haptics](https://store.steampowered.com/app/5086120/) | audio → haptics app, per-app, "feel" sliders | closed, ideas |
| own fw RE | `~/Documents/Projects/Steam Controller/analysis/HAPTICS_ENGINE.md` | own |

## Other devices
| What | Notes |
|---|---|
| Switch HD Rumble (Joy-Con LRAs) | dual-band freq + amp encoding. closest commercial analog to SC grips. RE: dekuNukem/Nintendo_Switch_Reverse_Engineering (verify). Steamless translates it |
| [Quest OpenXR haptics](https://developers.meta.com/horizon/documentation/native/android/mobile-openxr-haptic/) | `XR_FB_haptic_pcm` ([spec](https://registry.khronos.org/OpenXR/specs/1.1/man/html/XrHapticPcmVibrationFB.html), ≤4000 samples/buffer), `XR_FB_haptic_amplitude_envelope` ([spec](https://registry.khronos.org/OpenXR/specs/1.1/man/html/XrHapticAmplitudeEnvelopeVibrationFB.html)). Touch Plus (Quest 3) = VCM, PCM drives motor directly, hand-level only. Touch Pro: hand/thumb/index |
| [Monado haptics](https://monado.pages.freedesktop.org/monado/oxr__haptic_8c.html) | open OpenXR runtime, haptic path |
| Microsoft GameInput v2.2 | haptics API on PC |

## Trigger haptics
| What | Notes |
|---|---|
| DualSense adaptive triggers: mods for [Cyberpunk](https://www.thegamer.com/cyberpunk-2077-mod-dualsense-adaptive-trigger-pc/), RDR2, Control, Tomb Raider, RE | mostly via DSX |
| Xbox impulse triggers | `TriggerVibrationExtended` in Steam Input |
| [Triggermuscle](https://consensus.app/papers/details/w:00ed48ce-31ed-4755-89b6-7bd495e79344/?utm_source=claude_code) (2022) | variable trigger resistance → weight. big individual differences |
| SC 2026: no force triggers. → haptic pulse/tension on trigger pull (bow), pulling illusion | own idea |

## Event-driven haptics mods
| Project | What |
|---|---|
| [floh-bhaptics](https://www.nexusmods.com/arkenage/mods/1) | MelonLoader mods, game events → bHaptics vest. best blueprint |
| [Intiface Game Haptics Router](https://intiface.com/ghr) | XInput rumble hook → other devices |
| Nexus game mods | see `TO_DOWNLOAD.md` |

## Toolkits / formats
| What | Notes |
|---|---|
| [Syntacts](https://www.github.com/mahilab/Syntacts) | multi-actuator haptics, cue library, spatializer. MIT (verify) |
| Apple AHAP | transient + continuous events, param curves |
| Lofelt / Nice Vibrations `.haptic` | amp + freq envelopes + emphasis. check license |
| [VibraForge](https://www.alphaxiv.org/abs/2409.17420) | spatial vibrotactile prototyping |

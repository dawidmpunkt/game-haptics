# Open items (Steam Controller 2026)

Nexus pages → `/TO_DOWNLOAD.md`.

## Not yet read
- [ ] PadForge repo (github.com/hifihedgehog/PadForge): license, mixer code
- [ ] LiveHaptics `capture_linux.hpp`, `gui_qt.cpp`, LINUX-GUIDE.md
- [ ] sc2ds `usbipdcpp` submodule; how Proton picks up the virtual DualSense audio
- [ ] iczero/steam-controller-stuff (protocol RE, Rust audio player): license
- [ ] Lofelt/Nice Vibrations `.haptic` format + license; Apple AHAP spec
- [ ] Papers: Sound2Hap (2601.12245), Yun 2023/2025, Lee & Choi 2013, Tactile Brush
- [ ] Steamworks ISteamInput page verbatim (haptics section only came through a summary)
- [ ] PCGamingWiki HD-haptics list → pick owned games

## Hardware tests
Current list: `/TODO.md` §1a. Done:
- [x] Trackpad PCM via `0x87`/`0x89`: works. Push selector ≠ `0x86` target (RESEARCH.md §11)
- [x] Frequency response: LDV (`measurements/ldv/`)
- [x] PCM latency: grips 27–29 ms, pads 91 ms (Haptictest mic)

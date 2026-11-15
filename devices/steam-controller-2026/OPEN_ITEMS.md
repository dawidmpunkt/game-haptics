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

## Hardware tests (need the controller)
- [ ] Trackpad PCM via `0x87`/`0x89` target 3/4/5 (firmware says possible, untested)
- [ ] Simultaneous grip + pad PCM; bandwidth on USB / Puck / BT (Linux)
- [ ] Layering: PCM stream + click/tone voice on same actuator
- [ ] Latency: parametric (0x82/0x83) vs PCM; effect of `0x44` pacing
- [ ] Coexistence with Steam running (hidraw sharing)
- [ ] Measure grip/pad frequency response (sweep 0x84 + subjective rating)

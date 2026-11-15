# Sources (accessed 2026-11-15)

1. VideoCardz – Steam Controller available: https://videocardz.com/newz/steam-controller-is-now-available-valves-first-2026-hardware-release
2. Techaeris review: https://techaeris.com/2026/11/14/2026-steam-controller-review/
3. PCGamingWiki – HD haptics games: https://www.pcgamingwiki.com/wiki/List_of_games_that_support_HD_haptic_feedback
4. steamhardware.io – hacks & mods: https://steamhardware.io/articles/steam-controller/steam-controller-2026-hacks-mods
5. LiveHaptics (MIT): https://github.com/FamBoy32-dev/steam-controller-live-haptics
6. RenHDrum issue #5 – protocol measurements: https://github.com/trzz1214/RenHDrum/issues/5
7. PC Gamer – DSX Bluetooth haptics: https://www.pcgamer.com/hardware/controllers/dualsense-pc-gamers-have-been-vindicated-at-last-as-haptic-support-is-finally-here-though-no-thanks-to-sony/
8. wine-devel – DualSense audio channels: https://www.winehq.org/pipermail/wine-devel/2022-July/222742.html
9. Gist – DualSense haptics via audio ch 3/4: https://gist.github.com/DJm00n/f5e3062d54cc675827e5578f904efe0d
10. Steamworks ISteamInput: https://partner.steamgames.com/doc/api/isteaminput
11. SDL issue #15926 (trackpad haptics declined): https://github.com/libsdl-org/SDL/issues/15926
12. SDL PR #16398: https://github.com/libsdl-org/SDL/pull/16398
13. SDL triton rumble fix: https://discourse.libsdl.org/t/sdl-fix-steam-controller-2026-triton-rumble-15558/67844
14. Linux 7.3 hid-steam: https://hwbusters.com/news/linux-7-3-gives-the-2026-steam-controller-a-real-kernel-driver-steam-client-not-required/
15. hid-steam patch v3: https://ratatoskr.run/linux-input/2026/08/17379255/t
16. GamingOnLinux Steam beta: https://gamingonlinux.com/2026/05/steam-beta-brings-even-more-steam-controller-tweaks-and-a-firmware-fix-for-linux
17. SteamHapticsPlayer: https://github.com/Pixel1011/SteamHapticsPlayer
18. Steamless XB-PS-NS (MIT, VIIPER GPLv3): https://github.com/david419kr/steamless-controller-XB-PS-NS
19. sc26re: https://github.com/mwdmwd/sc26re
20. SteamControllerBridge: https://github.com/Icedomega13/SteamControllerBridge
21. SteamPadBridge: https://github.com/cakama3a/SteamPadBridge
22. steam-puck-bridge: https://github.com/konikvranik/steam-puck-bridge
23. 7 Days to Die DualSense mod: https://www.nexusmods.com/7daystodie/mods/11826
24. Cyberpunk adaptive triggers mod: https://www.thegamer.com/cyberpunk-2077-mod-dualsense-adaptive-trigger-pc/
25. RE Requiem DualSense mod: https://www.nexusmods.com/residentevilrequiem/mods/42
26. floh-bhaptics example (Arken Age): https://www.nexusmods.com/arkenage/mods/1
27. Intiface Game Haptics Router: https://intiface.com/ghr
28. Steam Input concepts: https://partner.steamgames.com/doc/features/steam_controller/concepts
29. DSX (Paliverse): https://github.com/paliverse/dualsensex
30. Microsoft GameInput v2.2 haptics: https://developer.microsoft.com/en-us/games/articles/2025/09/gameinput-pc-update-adds-haptics-motion-and-more/

## License status for possible code reuse
- LiveHaptics: **MIT**. It credits TritonLib and SDL/Valve structs (zlib).
- Steamless XB-PS-NS: **MIT**. Its bundled VIIPER is **GPLv3**.
- SDL: zlib.
- Others: not checked yet. Check before reusing any code.

## Round 2
31. PadForge – SC haptics internals: https://padforge.org/docs/reference/steam-controller-haptics-internals/ (+ /controller-audio-internals/) – license not stated
32. sc2ds (SC as virtual DualSense on Linux/usbip): https://github.com/ga2mer/sc2ds – **no license → ideas only**
33. SDL commit bc0cbbd (Triton trigger clicks + haptic passthrough): https://discourse.libsdl.org/t/sdl-hidapi-expose-steam-controller-trigger-clicks-and-haptics/69799 – zlib
34. DS5Dongle-Studio: https://github.com/artzox/DS5Dongle-Studio – MIT (derivative of awalol/DS5Dongle)
35. sendement/dualsense-haptics: https://github.com/sendement/dualsense-haptics – MIT (+ MPL-2.0 saxense port)
36. DualSenseX (old GitHub version): https://github.com/Paliverse/DualSenseX – no license file
37. Fancy Haptics (Steam 5086120, closed source, **no code reuse**): https://store.steampowered.com/app/5086120/
38. Own firmware RE: ~/Documents/Projects/Steam Controller/analysis/HAPTICS_ENGINE.md, sc2-research/docs/HAPTICS.md
39. iczero/steam-controller-stuff: https://github.com/iczero/steam-controller-stuff
40. Papers: see docs/HAPTIC_DESIGN.md (Yun 2023/2025, Sound2Hap 2026, Romano 2011, Remache-Vinueza 2024, Pietrzak 2025, HaptoFlow, Haptic Tracing, VibraForge)

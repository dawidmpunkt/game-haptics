# Credits

## Code
µ-law = own implementation of ITU-T G.711.
- Jellybit/DualSense-Haptic-Designer, https://github.com/Jellybit/DualSense-Haptic-Designer (master, read 2026-11-18), MIT, Copyright (c) 2026 Jellybit: grain formulas + clip/material numbers ported to Python in `workstation/effects.py` `Hits` (from `src/renderer/src/haptics/dsp.ts` GrainVoice, `src/renderer/src/designer/clips/model.ts`); ideas: 10 ms param smoothing (`_ramp`), per-channel clip warning (GUI limiter line). MIT notice: see `THIRD_PARTY_LICENSES.md`.

## Protocol knowledge / ideas
- iczero/steam-controller-stuff, mwdmwd/sc26re: haptic report RE
- RenHDrum issue #5 (iafx): measurements
- LiveHaptics (FamBoy32-dev, MIT): arm sequence, re-arm, pacing idea
- PadForge docs: report 0x83 layout, tone stop (gain 0x80)
- SDL (zlib): report IDs 0x80–0x85
- own firmware RE (`~/Documents/Projects/Steam Controller/analysis`)
- own Haptictest (`~/Documents/Claude/Haptictest/sc2_play.py`): push-selector table, right-pad fix probe (`tp_right_selector()`), reboot report
- own LDV measurements (`~/Documents/Projects/Haptictest/`, Polytec; FFT via own Vibrometry-Analysis-Tools)

## DSP (formulas / ideas, no code copied)
- R. Bristow-Johnson, "Audio EQ Cookbook": peaking + band-pass biquad formulas
- AutoEq (jaakkopasanen, MIT): idea of fitting PEQ filters to a target curve. Own greedy implementation

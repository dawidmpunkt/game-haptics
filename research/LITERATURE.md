# Literature

Reference list, not a reading list. Reading list = `TO_READ.md`.
Physics of real vibration sources (impact, floor, air, water) + datasets: `VIBRATION_SOURCES.md`.

## Envelope on carrier: where it comes from
- Old idea: **channel vocoder** (Dudley, 1939) → **tactile vocoder** for deaf people (1970s/80s aids). (lineage from memory, verify)
- Overview: [Kappers 2021, tactile speech devices review](https://consensus.app/papers/details/w:c6e55ddf-ea6b-47d2-8445-2d0908f534a1/?utm_source=claude_code): dynamic patterns > static, more vibrators ≠ better
- [Fletcher 2023, multi-band](https://consensus.app/papers/details/w:5173304a-ed13-43f0-9d5e-2f245a3c0a4e/?utm_source=claude_code): 1 → 8 bands +8.4 % phonemes
  Band envelopes modulate fixed vibration tones the skin feels well.
- Current version: Fletcher et al. (haptic hearing aids). 8 bands → 8 low tones, 1 wrist site.
  - [formant focusing, 2024](https://consensus.app/papers/details/w:efe3c76e-62af-437e-a528-14faea201133/?utm_source=claude_code)
  - [envelope expansion, 2024](https://consensus.app/papers/details/w:357c6655-74db-40f4-a89d-b7c7d4ed1694/?utm_source=claude_code): +10 % vowels, better in noise
  - [spectral peak picking, 2025](https://consensus.app/papers/details/w:41b1abfc-6650-4ef8-8dfc-0297c873af99/?utm_source=claude_code): send only strongest bands
  → base for **speech vocoder** idea
- Music → touch: [review, Sensors 2021](https://consensus.app/papers/details/w:0b516ba3-f8de-4a5d-9208-30f6381c2a6d/?utm_source=claude_code); [Marozeau 2026](https://consensus.app/papers/details/w:837dc81a-63e3-4d4c-b91b-693673254425/?utm_source=claude_code): **fast envelope matters, fine structure barely**. Sawtooth good for pitch. Tactile "missing fundamental" exists.
- Games: Lee & Choi CHI 2013 "perception-level translation" (from memory, verify); Yun 2023/2025; Sound2Hap 2026.
- DS5Dongle's 90 Hz: engineering choice, no paper given.

## Skin sensitivity
- Flutter < ~60 Hz (Meissner), "hum" > ~60 Hz (Pacinian). Max sensitivity ~160–250 Hz depending on site.
  - [Birznieks 2019](https://consensus.app/papers/details/w:00ecfaf5-dc81-4e64-986f-e28ced75df59/?utm_source=claude_code): spike *pattern* sets felt frequency, not receptor type
  - [Bensmaïa 2005](https://consensus.app/papers/details/w:2ebe03c8-10ff-4e7f-bc47-e300d002b98f/?utm_source=claude_code): Pacinian = frequency-tuned minichannels, multiple components felt in parallel
  - [Ng 2022](https://consensus.app/papers/details/w:f93ca7f3-ddf3-4d6c-a896-5be5d09abe6b/?utm_source=claude_code): intensity rises with pulse rate up to ~100 Hz, then plateau
- **Direction (normal vs tangential)**: your hunch is right
  - [De Pra 2022](https://consensus.app/papers/details/w:bcc6876e-b85e-4aff-9e2a-98e67ae7cb0b/?utm_source=claude_code): finger, 250 Hz. normal threshold depends on press force; **tangential doesn't, and ≈ best normal threshold**. → grip strength matters less for lateral vibration
  - [Miyaoka 2006](https://consensus.app/papers/details/w:53936f1a-e0a0-48c8-b679-82fd3086c9be/?utm_source=claude_code): forearm. normal U-curve min ~100 Hz; tangential curve differs (min < 50 Hz, again > 75 Hz). Different receptors
  - [Consigny 2023](https://consensus.app/papers/details/w:de7a3ba4-1315-44ed-834b-38906d863a4c/?utm_source=claude_code): wrist, normal, max ~160 Hz
  - open: LRA axis in SC grips/pads? (x/y/z) → check teardown

## Spatial
- Phantom / funneling / apparent motion: [Remache-Vinueza 2024](https://consensus.app/papers/details/w:13bf3b55-27a3-4cdf-9811-bc6a7f0e1712/?utm_source=claude_code), [rabbit vs funneling, hand-held 2024](https://consensus.app/papers/details/w:1429376b-b140-456a-ae95-abd7b7e6d083/?utm_source=claude_code), [Pietrzak 2025](https://consensus.app/papers/details/w:ba1da8eb-6cf7-43f9-a400-8e451c780f84/?utm_source=claude_code), Israr & Poupyrev *Tactile Brush* 2011
- [Haptic Tracing 2025](https://www.alphaxiv.org/abs/2508.19703), [VibraForge 2024](https://www.alphaxiv.org/abs/2409.17420)

## Games / experience
- [Juicy haptics, CHI 2021](https://consensus.app/papers/details/w:48864242-91a0-4cb7-baf4-c9d8525856f2/?utm_source=claude_code): haptic embellishments → enjoyment, immersion
- [FPS controller vs vest 2022](https://consensus.app/papers/details/w:0b5165dd-eb23-4853-aa4a-b034cb202f76/?utm_source=claude_code): trend to more awareness of surroundings, not significant
- [Comparing haptics hand tracking vs controllers, 2026](https://www.alphaxiv.org/abs/2609.21869)

## Generation / textures
- [Romano 2011](https://consensus.app/papers/details/w:62f52863-3772-4d30-ad35-0b113940ed67/?utm_source=claude_code): textures from recorded acceleration, LPC
- [Heravi 2024](https://consensus.app/papers/details/w:e9466f50-feb6-437a-a7c7-7d2eb67980c7/?utm_source=claude_code), [TexSenseGAN 2024](https://www.alphaxiv.org/abs/2407.11467), [HaptoFlow 2026](https://www.alphaxiv.org/abs/2608.01974), [HapticLDM 2026](https://www.alphaxiv.org/abs/2605.09971) text → vibration, [Scene2Hap 2025](https://www.alphaxiv.org/abs/2504.19611)

## Pseudo-force
- Pulling illusion (asymmetric vibration): [AIST 2026](https://www.alphaxiv.org/abs/2609.10566) + older Amemiya / Rekimoto "Traxion" work (verify). → bow draw, trigger tension

## Triggers
- [Triggermuscle 2022](https://consensus.app/papers/details/w:00ed48ce-31ed-4755-89b6-7bd495e79344/?utm_source=claude_code)

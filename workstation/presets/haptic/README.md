# .haptic clips
Meta Haptics Studio exports (`.haptic`, format v1) go here. Use them in a preset layer:
`{"gen": "haptic", "p": {"file": "<name>.haptic", "acf": "grip" | "pad"}, "pos": {"x": 0, "y": 0}}`.
Optional `amp_scale` (0..) and `freq_shift` (-1..1). Rendering: `workstation/haptic_clip.py` (ported from Meta's MIT SDK).
Only own designs here; third-party clips (e.g. Phanto, Oculus SDK License) stay outside the repo.

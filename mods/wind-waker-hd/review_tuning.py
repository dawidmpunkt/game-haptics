"""Per-layer tuning for the effect review GUI (no Qt; own code, 2026-11-18).

Tune = one dict per preset layer: on (bool), gain_db (offset), delay_ms (start offset), phase (carrier, 0..1 cycle),
am_phase (0..1 of the AM period). Applied to a copy of the preset for playback; write_preset() bakes gain/delay/phase
into the preset JSON (unticked layers are never deleted).
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

PHASE_GENS = ("tone", "pulses", "swell", "sweep")  # generators with a carrier phase ("phase" param)


def default_tune(preset):
    return [dict(on=True, gain_db=0.0, delay_ms=0.0, phase=None, am_phase=None) for _ in preset["layers"]]


def has_phase(L):
    return not L.get("voice") and L.get("gen") in PHASE_GENS


def has_am(L):
    return not L.get("voice") and L.get("gen") in ("tone", "sweep") and bool(L.get("p", {}).get("am_hz"))


def is_default(t):
    return t["on"] and not t["gain_db"] and not t["delay_ms"] and t["phase"] is None and t["am_phase"] is None


def _tuned_layer(L, t):
    L = copy.deepcopy(L)
    if t["gain_db"]:
        L["gain_db"] = round(L.get("gain_db", 0) + t["gain_db"], 1)
    if t["delay_ms"]:
        L["start"] = round(L.get("start", 0.0) + t["delay_ms"] / 1000, 4)
    if t["phase"] is not None and has_phase(L):
        L.setdefault("p", {})["phase"] = t["phase"]
    if t["am_phase"] is not None and has_am(L):
        L.setdefault("p", {})["am_phase"] = t["am_phase"]
    return L


def apply(preset, tune, keep_all=False, keep_off_pcm=False):
    """(tuned preset copy, {orig layer index: index in the copy}). Unticked layers dropped (unless keep_all;
    keep_off_pcm keeps unticked synthesized layers so the GUI can mute/unmute them live, voice layers are still
    dropped); duck keys renumbered, a duck whose key layer was dropped is removed."""
    p = copy.deepcopy(preset)
    keep = [i for i, t in enumerate(tune)
            if keep_all or t["on"] or (keep_off_pcm and not preset["layers"][i].get("voice"))]
    idx = {i: j for j, i in enumerate(keep)}
    layers = []
    for i in keep:
        L = _tuned_layer(preset["layers"][i], tune[i])
        if L.get("duck"):
            k = L["duck"].get("by", 0) - 1
            if k in idx:
                L["duck"] = dict(L["duck"], by=idx[k] + 1)
            else:
                L.pop("duck")
        layers.append(L)
    p["layers"] = layers
    return p, idx


def note_line(tune):
    """'tuned: L1 -3 dB, L3 off, ...' or '' when everything is default."""
    parts = []
    for i, t in enumerate(tune):
        if is_default(t):
            continue
        bits = [] if t["on"] else ["off"]
        if t["gain_db"]:
            bits.append(f"{t['gain_db']:+g} dB")
        if t["delay_ms"]:
            bits.append(f"delay +{t['delay_ms']:g} ms")
        if t["phase"] is not None:
            bits.append(f"phase {t['phase']:g}")
        if t["am_phase"] is not None:
            bits.append(f"AM phase {t['am_phase']:g}")
        parts.append(f"L{i + 1} " + " ".join(bits))
    return ("tuned: " + ", ".join(parts)) if parts else ""


def merge_note(text, line, prefix="tuned:"):
    """Replace the line starting with prefix in a note (or append it); empty line removes it."""
    rows = [r for r in text.splitlines() if not r.startswith(prefix)]
    if line:
        rows.append(line)
    return "\n".join(rows).strip()


def write_preset(path: Path, tune):
    """Bake gain/delay/phase offsets into the preset file (all layers kept). Returns the new preset dict."""
    text = path.read_text()
    p = json.loads(text)
    p["layers"] = [_tuned_layer(L, t) for L, t in zip(p["layers"], tune)]
    path.write_text(json.dumps(p, indent=1, ensure_ascii="\\u" in text) + "\n")
    return p

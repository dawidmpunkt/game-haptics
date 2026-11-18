"""effects_audit.py <repo> [preset ...]  (toolbox haptics). Own code, 2026-11-18.
Offline audit: render every preset through the engine's mix path (dry sink, no device).
Stages (same seed): raw (no EQ, no limiter), eq (EQ, no limiter), full (EQ + tanh limiter).
Per group (grips, pads): rms dBFS, share of energy > 300 Hz (dB), peak, limiter distortion (dB vs signal)."""
import sys, json
from pathlib import Path
import numpy as np
REPO = Path(sys.argv[1]); sys.path.insert(0, str(REPO))
from workstation import sc2026 as sc
from workstation.engine import HapticEngine, Settings, BLOCK
from workstation.effects import load_presets, SR, ACTUATORS

GROUPS = {"grips": ("grip_l", "grip_r"), "pads": ("pad_l", "pad_r")}


def held(p):
    return any(L.get("dur") is None and (not L.get("voice") or L.get("rate")) for L in p["layers"])


def render(p, eq, lim):
    s = Settings(eq=eq, limiter_drive=lim)
    e = HapticEngine(sc.open_sink(None, dry=True), s, record=True)
    inst = e.play(p, seed=1)
    n_hold = int((3.0 if held(p) else 0.0) * SR / BLOCK)
    t, k = 0.0, 0
    while k < int(8 * SR / BLOCK):
        if k == n_hold:
            inst.release()
        e.render_block(t); t += BLOCK / SR; k += 1
        if k > n_hold and inst.finished:
            break
    rec = {a: np.concatenate(e.rec[a]) for a in e.rec}
    return rec, len(e.voice_log)


def hf_share(x):
    X = np.abs(np.fft.rfft(x * np.hanning(len(x)))) ** 2
    f = np.fft.rfftfreq(len(x), 1 / SR)
    tot = X.sum()
    return 10 * np.log10(X[f > 300].sum() / tot + 1e-12) if tot > 1e-12 else None


def stats(raw, eqo, full):
    out = {}
    for g, acts in GROUPS.items():
        r = np.concatenate([raw[a] for a in acts]); q = np.concatenate([eqo[a] for a in acts])
        y = np.concatenate([full[a] for a in acts])
        if np.sqrt(np.mean(y ** 2)) < 1e-4:
            out[g] = None; continue
        kk = np.dot(y, q) / max(np.dot(q, q), 1e-12)
        dist = 10 * np.log10(np.mean((y - kk * q) ** 2) / np.mean(y ** 2) + 1e-12)
        out[g] = dict(rms=20 * np.log10(np.sqrt(np.mean(y ** 2))), hf_raw=hf_share(r), hf_eq=hf_share(q),
                      hf_out=hf_share(y), peak_in=float(np.max(np.abs(q))), dist=dist)
    return out


def fmt(v):
    return "   -  " if v is None else f"{v:6.1f}"


names = sys.argv[2:] or None
pre = load_presets(REPO / "workstation" / "presets")
print(f"{'preset':20s} grp   | rms dB | >300Hz dB raw/eq/out     | peak_in | lim dist dB | voices")
res = {}
for name, p in pre.items():
    if names and name not in names:
        continue
    raw, _ = render(p, False, 0.0); eqo, _ = render(p, True, 0.0); full, nv = render(p, True, 1.5)
    st = stats(raw, eqo, full); res[name] = st
    for g, d in st.items():
        if d:
            print(f"{name:20s} {g:5s} | {fmt(d['rms'])} | {fmt(d['hf_raw'])} {fmt(d['hf_eq'])} {fmt(d['hf_out'])} | {d['peak_in']:7.2f} | {fmt(d['dist'])}      | {nv}")
    if not any(st.values()):
        print(f"{name:20s} (no PCM)                                                    | {nv}")


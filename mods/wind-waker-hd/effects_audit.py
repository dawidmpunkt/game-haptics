"""effects_audit.py <repo> [--layers] [--json out.json] [--pad-cap HZ] [preset ...]  (toolbox haptics). Own code, 2026-11-18.
--layers: layer interaction per preset (VIBRATION_SOURCES.md §8): interference (mix energy vs sum of layer
energies), share of 50 ms windows where the mix dips >3 dB below the layers' power sum, and per layer pair on the
strongest actuator: correlation, level difference, dominant frequencies, beat rate, masking guess.
Thresholds (beat 0.3-20 Hz at <10 dB level difference; masked = >10 dB weaker within +-30 % frequency) are own
heuristics, not from a paper. Pre-EQ, pre-limiter (EQ is linear per actuator; layers share it).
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
    s = Settings(eq=eq, limiter_drive=lim, eq_pad_low_cap_hz=PADCAP)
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


WIN = int(0.05 * SR)


def render_layers(p):
    e = HapticEngine(sc.open_sink(None, dry=True), Settings(eq=False, limiter_drive=0.0), record=False)
    inst = e.play(p, seed=1); inst.capture()
    n_hold = int((3.0 if held(p) else 0.0) * SR / BLOCK)
    t, k = 0.0, 0
    while k < int(8 * SR / BLOCK):
        if k == n_hold:
            inst.release()
        e.render_block(t); t += BLOCK / SR; k += 1
        if k > n_hold and inst.finished:
            break
    return [{a: np.concatenate(L[a]) for a in L} for L in inst.layer_rec]


def wpow(x):
    m = len(x) // WIN * WIN
    return np.mean(x[:m].reshape(-1, WIN) ** 2, axis=1)


def dom_f(x):
    X = np.abs(np.fft.rfft(x * np.hanning(len(x)))); f = np.fft.rfftfreq(len(x), 1 / SR)
    return float(f[1:][np.argmax(X[1:])]) if len(x) > 16 else 0.0


def layer_stats(name, p):
    pcm = [i for i, L in enumerate(p["layers"]) if not L.get("voice")]
    if len(pcm) < 2:
        return None
    rec = render_layers(p)
    act = max(ACTUATORS, key=lambda a: sum(np.sum(rec[i][a] ** 2) for i in pcm))
    xs = {i: rec[i][act] for i in pcm}
    mix = sum(xs.values()); E = {i: float(np.sum(x ** 2)) for i, x in xs.items()}
    out = dict(act=act, interf_db=10 * np.log10(np.sum(mix ** 2) / max(sum(E.values()), 1e-12)))
    ps = sum(wpow(x) for x in xs.values()); pm = wpow(mix); on = ps > ps.max() * 1e-3
    out["dip_share"] = float(np.mean(pm[on] < 0.5 * ps[on])) if on.any() else 0.0
    pairs = []
    for ii, i in enumerate(pcm):
        for j in pcm[ii + 1:]:
            pi, pj = wpow(xs[i]), wpow(xs[j])
            if pi.max() < 1e-12 or pj.max() < 1e-12:
                continue
            ov = (pi > pi.max() * 1e-2) & (pj > pj.max() * 1e-2)
            if not ov.any():
                continue
            mask = np.repeat(ov, WIN); m = len(mask)
            a, b = xs[i][:m][mask], xs[j][:m][mask]
            rho = 2 * np.dot(a, b) / max(np.dot(a, a) + np.dot(b, b), 1e-12)
            ld = 10 * np.log10(np.median(pi[ov]) / np.median(pj[ov]))
            fi, fj = dom_f(a), dom_f(b)
            beat = abs(fi - fj) if 0.3 < abs(fi - fj) < 20 and abs(ld) < 10 else None
            masked = (j if ld > 0 else i) + 1 if abs(ld) > 10 and max(fi, fj) / max(min(fi, fj), 1) < 1.3 else None
            pairs.append(dict(pair=f"{i + 1}+{j + 1}", overlap_s=float(ov.sum() * WIN / SR), rho=float(rho),
                              level_diff_db=float(ld), f=[round(fi), round(fj)], beat_hz=beat, masked_layer=masked))
    out["pairs"] = pairs
    return out


args = sys.argv[2:]
LAYERS = "--layers" in args
opt = {k: args[args.index(k) + 1] for k in ("--json", "--pad-cap") if k in args}
JSON = opt.get("--json")
PADCAP = float(opt.get("--pad-cap", 0.0))
names = [a for a in args if not a.startswith("--") and a not in opt.values()] or None
pre = load_presets(REPO / "workstation" / "presets")
res = {}
if LAYERS:
    print(f"{'preset':22s} act    | interf dB | dips>3dB | pairs: overlap s, rho, level diff dB, f Hz, beat, masked")
    for name, p in pre.items():
        if names and name not in names:
            continue
        st = layer_stats(name, p)
        if not st:
            continue
        res[name] = st
        pr = "; ".join(f"{q['pair']}: {q['overlap_s']:.2f}s rho {q['rho']:+.2f} dL {q['level_diff_db']:+.0f} "
                       f"f {q['f'][0]}/{q['f'][1]}" + (f" BEAT {q['beat_hz']:.0f}Hz" if q['beat_hz'] else "")
                       + (f" MASKED L{q['masked_layer']}" if q['masked_layer'] else "") for q in st["pairs"])
        print(f"{name:22s} {st['act']:6s} | {st['interf_db']:+8.1f}  | {st['dip_share'] * 100:6.0f} % | {pr}")
else:
    print(f"{'preset':20s} grp   | rms dB | >300Hz dB raw/eq/out     | peak_in | lim dist dB | voices")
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
if JSON:
    Path(JSON).write_text(json.dumps(res, indent=1))

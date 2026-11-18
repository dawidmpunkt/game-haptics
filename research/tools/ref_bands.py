"""Band-split envelope analysis of reference SFX (own code, 2026-11-18; VIBRATION_SOURCES.md §8).
Input: mono 16-bit WAVs (e.g. ffmpeg -i in.mp3 -ac 1 -ar 48000 out.wav). Samples are not in the repo.
Usage: python3 -I ref_bands.py <wav_dir> <out_dir>  -> table, ref_bands.json, one PNG per file."""
import sys, json, wave
from pathlib import Path
import numpy as np
from scipy.signal import butter, sosfiltfilt, find_peaks

BANDS = [(0, 32), (32, 80), (80, 160), (160, 300), (300, 1000), (1000, 4000), (4000, 20000)]
HOP = 0.005


def load(p):
    with wave.open(str(p)) as w:
        sr = w.getframerate(); x = np.frombuffer(w.readframes(w.getnframes()), np.int16) / 32768.0
    return x, sr


def band(x, sr, lo, hi):
    if lo == 0:
        sos = butter(4, hi, "lowpass", fs=sr, output="sos")
    elif hi >= sr / 2:
        sos = butter(4, lo, "highpass", fs=sr, output="sos")
    else:
        sos = butter(4, [lo, hi], "bandpass", fs=sr, output="sos")
    return sosfiltfilt(sos, x)


def env(y, sr):  # RMS envelope, 10 ms window, 5 ms hop
    h, w = int(HOP * sr), int(0.01 * sr)
    n = max(1, (len(y) - w) // h + 1)
    return np.array([np.sqrt(np.mean(y[i * h:i * h + w] ** 2)) for i in range(n)])


def shape(e):
    pk = int(np.argmax(e)); P = e[pk]
    if P < 1e-6:
        return None
    a10 = np.argmax(e >= 0.1 * P); a90 = np.argmax(e >= 0.9 * P)
    after = e[pk:]; d20 = np.argmax(after < 0.1 * P) if np.any(after < 0.1 * P) else len(after)
    on = e > 0.1 * P
    pks, _ = find_peaks(e, prominence=0.3 * P, distance=int(0.04 / HOP))
    att, dec = [], []
    for q in pks:
        v = e[q]; i = q
        while i > 0 and e[i] > 0.3 * v: i -= 1
        j = q
        while j < len(e) - 1 and e[j] > 0.3 * v: j += 1
        att.append((q - i) * HOP * 1000); dec.append((j - q) * HOP * 1000)
    med = lambda a: round(float(np.median(a))) if a else None
    return dict(hit_att_ms=med(att), hit_dec_ms=med(dec), peak_s=pk * HOP, attack_ms=(a90 - a10) * HOP * 1000, decay20_ms=d20 * HOP * 1000,
                active_s=on.sum() * HOP, hits=len(pks), hit_times=[round(p * HOP, 3) for p in pks][:12])


def mod_rate(e):  # dominant repetition of the envelope 0.3-8 Hz via autocorrelation
    if len(e) < int(2 / HOP):
        return None
    z = e - e.mean(); ac = np.correlate(z, z, "full")[len(z) - 1:]; ac /= ac[0] + 1e-12
    lo, hi = int(1 / 20 / HOP), int(1 / 0.3 / HOP)
    seg = ac[lo:min(hi, len(ac))]
    if not len(seg):
        return None
    k = int(np.argmax(seg)) + lo
    return dict(hz=round(1 / (k * HOP), 2), strength=round(float(ac[k]), 2))


def dom_freq(y, sr, hi):
    X = np.abs(np.fft.rfft(y * np.hanning(len(y)))); f = np.fft.rfftfreq(len(y), 1 / sr)
    m = (f > 5) & (f < hi)
    return float(f[m][np.argmax(X[m])])


def centroid_track(x, sr):
    h, w = int(0.01 * sr), int(0.02 * sr); out = []
    for i in range(0, len(x) - w, h):
        s = x[i:i + w] * np.hanning(w); X = np.abs(np.fft.rfft(s)) ** 2; f = np.fft.rfftfreq(w, 1 / sr)
        out.append((i / sr, float((f * X).sum() / (X.sum() + 1e-12)), float(X.sum())))
    return out


def main(src, dst):
    dst.mkdir(parents=True, exist_ok=True); res = {}
    try:
        import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    except ImportError:
        plt = None
    for p in sorted(src.glob("*.wav")):
        x, sr = load(p); tot = np.sum(x ** 2) + 1e-12; r = dict(dur_s=round(len(x) / sr, 3), bands={})
        envs = {}
        for lo, hi in BANDS:
            y = band(x, sr, lo, hi); e = env(y, sr); envs[(lo, hi)] = e
            b = dict(share_db=round(10 * np.log10(np.sum(y ** 2) / tot + 1e-12), 1), shape=shape(e), mod=mod_rate(e))
            if hi <= 300:
                b["dom_hz"] = round(dom_freq(y, sr, hi), 1)
            r["bands"][f"{lo}-{hi}"] = b
        ct = centroid_track(x, sr); P = max(c[2] for c in ct)
        act = [c for c in ct if c[2] > 0.01 * P]
        if act:
            r["centroid"] = dict(start=round(act[0][1]), at_peak=round(max(act, key=lambda c: c[2])[1]), end=round(act[-1][1]))
        res[p.stem] = r
        if plt:
            fig, ax = plt.subplots(figsize=(9, 4))
            for (lo, hi), e in envs.items():
                ax.plot(np.arange(len(e)) * HOP, 20 * np.log10(e + 1e-6), label=f"{lo}-{hi} Hz", lw=1)
            ax.set_ylim(-80, 0); ax.set_xlabel("s"); ax.set_ylabel("dBFS rms"); ax.set_title(p.stem); ax.legend(fontsize=7, ncol=4)
            fig.tight_layout(); fig.savefig(dst / f"{p.stem}.png", dpi=90); plt.close(fig)
    (dst / "ref_bands.json").write_text(json.dumps(res, indent=1))
    for n, r in res.items():
        print(f"\n## {n}  dur {r['dur_s']}s  centroid {r.get('centroid')}")
        for b, d in r["bands"].items():
            s = d["shape"] or {}
            print(f"  {b:>10} {d['share_db']:6.1f} dB  dom {d.get('dom_hz', '-'):>6}  peak {s.get('peak_s', '-')}  att {s.get('attack_ms', '-')}ms"
                  f"  dec20 {s.get('decay20_ms', '-')}ms  act {round(s.get('active_s', 0), 2)}s  hits {s.get('hits', '-')} hitA/D {s.get('hit_att_ms')}/{s.get('hit_dec_ms')}ms  mod {d['mod']}")


main(Path(sys.argv[1]), Path(sys.argv[2]))

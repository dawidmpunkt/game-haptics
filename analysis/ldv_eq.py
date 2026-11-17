"""LDV results → per-actuator response, EQ curves, distortion onset.

  toolbox run -c haptics python3 analysis/ldv_eq.py [DATA_DIR]

DATA_DIR = .../Haptictest/ldv_results/analysis_ldv (default: ~/Documents/Projects/Haptictest/...).
Writes measurements/ldv/: eq_curves.json, *.csv, *.png/pdf.

Inputs: merged H1 tables (comparison_*/..._amplitudes.xlsx) and per-tone segments.csv (THD).
Axes (Dawid, 2026-11-17): Z = normal to surface (towards user), Y = up/down, X = left/right.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import numpy as np
import openpyxl
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

DATA = Path(sys.argv[1] if len(sys.argv) > 1 else
            Path.home() / "Documents/Projects/Haptictest/ldv_results/analysis_ldv")
OUT = Path(__file__).resolve().parent.parent / "measurements" / "ldv"

AXES = ("Z", "Y", "X")
MAX_CUT_DB = 24.0      # EQ: cut at most this much (no boosts → no clipping)
SMOOTH_PTS = 3         # 1/12-oct grid → 3 points ≈ 1/4 oct smoothing
THD_LIMIT = 10.0       # % → "distorts"
SNR_MIN = 30.0         # dB, harmonics below this are not trusted

# actuator → per-axis xlsx, frequency column per mode, level columns per mode
ACT = {
    "sc2_grip": {
        "label": "SC 2026 grip LRA (left)",
        "xlsx": {"Z": "comparison_int-left_axis1/int-left_axis1_amplitudes.xlsx",
                 "Y": "comparison_int-left_axis2/int-left_axis2_amplitudes.xlsx",
                 "X": "comparison_int-left_axis3/int-left_axis3_amplitudes.xlsx"},
        "modes": {"pcm": ("PCM frequency (Hz)", "PCM {l} dBFS", (-18, -12, -6, 0)),
                  "fw": ("Firmware frequency (Hz)", "Firmware {l} dB", (-18, -12, -6, 0))},
        "runs": {"runs": "Z", "runs_axis2": "Y", "runs_axis3": "X"}, "tag": "int-left",
    },
    "sc2_pad": {
        "label": "SC 2026 trackpad (left)",
        "xlsx": {"Z": "comparison_tp-left_Z/tp-left_Z_amplitudes.xlsx",
                 "Y": "comparison_tp-left_Y/tp-left_Y_amplitudes.xlsx",
                 "X": "comparison_tp-left_X/tp-left_X_amplitudes.xlsx"},
        # pad clock ≈ 3906.25 Hz, not 4000: PCM and firmware tones both play ×0.9766 (segments f_peak/f_target)
        "f_scale": {"pcm": 0.9766},
        "modes": {"pcm": ("PCM frequency (Hz)", "PCM {l} dBFS", (-18, -12, -6, 0)),
                  # firmware plays 2.34 % low → use played frequency
                  "fw": ("Firmware played (Hz)", "Firmware {l} dB", (-18, -12, -6, 0))},
        "runs": {"runs": "Z", "runs_tpleft_y": "Y", "runs_tpleft_x2": "X"}, "tag": "tp-left",
    },
    "deck_pad": {
        "label": "Steam Deck trackpad (left)",
        "xlsx": {a: "comparison_deck_left/deck_left_amplitudes.xlsx" for a in AXES},
        "modes": {"fw": ("Frequency (Hz)", "{a} axis, {l} dB", (-12, 0, 6))},
        "runs": {"runs": "Z", "runs_deck_axis2": "Y", "runs_deck_axis3": "X"}, "tag": "deck_left",
    },
}


def read_xlsx(path):
    ws = openpyxl.load_workbook(path, read_only=True, data_only=True).worksheets[0]
    rows = list(ws.iter_rows(values_only=True))
    head = rows[0]
    data = [r for r in rows[2:] if isinstance(r[0], (int, float))]
    return {h: np.array([np.nan if r[i] is None else float(r[i]) for r in data]) for i, h in enumerate(head)}


def response(act):
    """{mode: {"f": arr, "levels": [..], "axes": {axis: {level: H1 arr}}, "total": {level: arr}}}"""
    cfg = ACT[act]
    out = {}
    for mode, (fcol, lfmt, levels) in cfg["modes"].items():
        axes = {}
        f = None
        for ax in AXES:
            t = read_xlsx(DATA / cfg["xlsx"][ax])
            f = t[fcol] * cfg.get("f_scale", {}).get(mode, 1.0)
            axes[ax] = {}
            for l in levels:
                ls = f"+{l}" if l > 0 else str(l)
                axes[ax][l] = t[lfmt.format(l=ls, a=ax)]
        total = {l: np.sqrt(sum(axes[a][l] ** 2 for a in AXES)) for l in levels}
        out[mode] = {"f": f, "levels": levels, "axes": axes, "total": total}
    return out


def db(x):
    return 20 * np.log10(np.maximum(x, 1e-6))


def smooth(y, n=SMOOTH_PTS):
    if n <= 1:
        return y
    k = np.ones(n) / n
    yp = np.pad(y, n // 2, mode="edge")
    return np.convolve(yp, k, mode="valid")


def flat_band(f, r, floor):
    """widest contiguous range where (smoothed) response ≥ floor → EQ can make it flat."""
    ok = r >= floor
    best, cur = (None, None, 0), None
    for i, v in enumerate(ok):
        if v and cur is None:
            cur = i
        if (not v or i == len(ok) - 1) and cur is not None:
            j = i if v else i - 1
            if j - cur + 1 > best[2]:
                best = (cur, j, j - cur + 1)
            cur = None
    return [round(float(f[best[0]]), 1), round(float(f[best[1]]), 1)] if best[0] is not None else None


def eq_curve(resp_db):
    """Cut-only EQ: everything louder than (peak - MAX_CUT_DB) is cut down to that floor.
    Returns (eq_db ≤ 0, floor_db). Flat result wherever response ≥ floor."""
    r = smooth(resp_db)
    floor = np.nanmax(r) - MAX_CUT_DB
    return np.minimum(0.0, floor - r), floor


# ---------- distortion from segments.csv ----------

def load_segments(act):
    cfg = ACT[act]
    idx = list(csv.DictReader(open(DATA.parent / "run_index.csv")))
    best = {}  # (mode, axis, level, f_round) → row
    for r in idx:
        if r["analysed"] != "True" or cfg["tag"] not in r["run"] or r["folder"] not in cfg["runs"]:
            continue
        seg = DATA / r["run"] / "segments.csv"
        if not seg.exists():
            continue
        axis = cfg["runs"][r["folder"]]
        mode = "fw" if ("fwtone" in r["run"] or act == "deck_pad") else "pcm"
        for s in csv.DictReader(open(seg)):
            if s.get("overrange") == "True" or s.get("sq_low") == "True":
                continue
            key = (mode, axis, round(float(s["level"])), round(float(s["f_target_hz"])))
            snr = float(s["snr_db"])
            if key not in best or snr >= best[key][0]:
                best[key] = (snr, s)
    return {k: v[1] for k, v in best.items()}


def distortion(act, resp):
    """Total THD (all axes, H2–H5 vs H1 vector sums) per mode/level/freq + onset level per freq."""
    segs = load_segments(act)
    out = {}
    for mode, R in resp.items():
        fs = sorted({k[3] for k in segs if k[0] == mode})
        thd = {}
        for l in R["levels"]:
            vals = []
            for f in fs:
                h1 = hh = 0.0
                ok = all((mode, ax, l, f) in segs for ax in AXES)  # need all 3 axes
                for ax in AXES if ok else ():
                    s = segs[(mode, ax, l, f)]
                    a1 = float(s["h1_mm_s"])
                    h1 += a1 ** 2
                    if float(s["snr_db"]) >= SNR_MIN:
                        hh += sum(float(s[f"h{n}_mm_s"]) ** 2 for n in range(2, 6))
                vals.append(100 * np.sqrt(hh / h1) if ok and h1 > 0 else np.nan)
            thd[l] = np.array(vals)
        # onset = lowest level with THD > limit AND ≥ 2× (6 dB) the THD at the lowest level (level-driven).
        # baseline = THD > limit already at the lowest level (harmonics hitting a resonance, not overdrive).
        onset, baseline = [], []
        l0 = R["levels"][0]
        for i, f in enumerate(fs):
            b = thd[l0][i]
            baseline.append(bool(b > THD_LIMIT))
            lv = [l for l in R["levels"][1:] if not np.isnan(b) and thd[l][i] > THD_LIMIT and thd[l][i] >= 2 * b]
            onset.append(min(lv) if lv else None)
        out[mode] = {"f": np.array(fs, float), "thd": thd, "onset": onset, "baseline": baseline}
    return out


def compression(R):
    """Gain of the last level step (dB) vs nominal; < nominal - 1.5 → compressing."""
    ls = R["levels"]
    a, b = ls[-2], ls[-1]
    return db(R["total"][b]) - db(R["total"][a]), b - a


# ---------- output ----------

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    js = {"_about": {
        "quantity": "velocity peak of fundamental, vector sum of Z/Y/X, mm/s → dB re 1 mm/s",
        "axes": "Z normal to surface (towards user), Y up/down, X left/right",
        "eq": f"cut-only, smoothed {SMOOTH_PTS} pts (1/12 oct grid), max cut {MAX_CUT_DB} dB; "
              "eq_db = gain to apply at f (≤ 0). flat target = flat velocity",
        "thd": f"H2–H5 vs H1, all axes, harmonics only where H1 SNR ≥ {SNR_MIN} dB; "
               f"onset_level = lowest level with THD > {THD_LIMIT} % and ≥ 2x THD at lowest level (level-driven); "
               "baseline_high = THD > limit already at lowest level (harmonics on a resonance)",
        "source": "Haptictest LDV 2026-10-02/07 (Polytec), see measurements/ldv/LDV_EQ.md"}}
    summary = []
    for act, cfg in ACT.items():
        resp = response(act)
        dist = distortion(act, resp)
        js[act] = {"label": cfg["label"]}
        for mode, R in resp.items():
            f = R["f"]
            e = {"f_hz": [round(x, 2) for x in f], "levels": {}}
            for l in R["levels"]:
                rdb = db(R["total"][l])
                eq, floor = eq_curve(rdb)
                e["levels"][str(l)] = {
                    "resp_db": [round(x, 2) for x in rdb],
                    "eq_db": [round(x, 2) for x in eq],
                    "flat_level_db": round(float(floor), 2),
                    "flat_band_hz": flat_band(f, smooth(rdb), floor),
                    "dominant_axis": max(AXES, key=lambda a: np.nanmax(R["axes"][a][l])),
                    "peak_hz": round(float(f[np.nanargmax(R["total"][l])]), 1),
                }
            D = dist[mode]
            e["thd"] = {"f_hz": D["f"].tolist(),
                        "pct": {str(l): [None if np.isnan(x) else round(float(x), 2) for x in D["thd"][l]]
                                for l in R["levels"]},
                        "onset_level": D["onset"], "baseline_high": D["baseline"]}
            g, nom = compression(R)
            e["last_step_gain_db"] = {"nominal": nom, "median": round(float(np.nanmedian(g)), 2)}
            js[act][mode] = e
            # CSV for own plotting
            with open(OUT / f"{act}_{mode}.csv", "w", newline="") as fh:
                w = csv.writer(fh)
                w.writerow(["f_hz"] + [f"resp_db_{l}" for l in R["levels"]] + [f"eq_db_{l}" for l in R["levels"]]
                           + [f"{a}_mm_s_{l}" for a in AXES for l in R["levels"]]
                           + [f"vel_mm_s_{l}" for l in R["levels"]] + [f"disp_um_{l}" for l in R["levels"]]
                           + [f"acc_m_s2_{l}" for l in R["levels"]])
                for i in range(len(f)):
                    w.writerow([f[i]] + [e["levels"][str(l)]["resp_db"][i] for l in R["levels"]]
                               + [e["levels"][str(l)]["eq_db"][i] for l in R["levels"]]
                               + [R["axes"][a][l][i] for a in AXES for l in R["levels"]]
                               + [round(float(R["total"][l][i]), 4) for l in R["levels"]]
                               # sine: disp = v / 2πf, acc = v · 2πf (peak values, |Z,Y,X|)
                               + [round(float(R["total"][l][i] / (2 * np.pi * f[i]) * 1000), 3) for l in R["levels"]]
                               + [round(float(R["total"][l][i] * 2 * np.pi * f[i] / 1000), 3) for l in R["levels"]])
            with open(OUT / f"{act}_{mode}_thd.csv", "w", newline="") as fh:
                w = csv.writer(fh)
                w.writerow(["f_hz"] + [f"thd_pct_{l}" for l in R["levels"]] + ["onset_level"])
                for i, fz in enumerate(D["f"]):
                    w.writerow([fz] + [e["thd"]["pct"][str(l)][i] for l in R["levels"]] + [D["onset"][i]])
            summary.append((act, mode, R, dist[mode], e))
    json.dump(js, open(OUT / "eq_curves.json", "w"), indent=1)
    plots(summary)
    report(summary)


def plots(summary):
    cols = {-18: "#9ecae1", -12: "#4292c6", -6: "#2171b5", 0: "#08306b", 6: "#e6550d"}
    # 1) response + EQ per actuator (PCM if available, else fw)
    fig, axs = plt.subplots(2, 3, figsize=(16, 8.5), sharex=True)
    for j, act in enumerate(ACT):
        rows = [s for s in summary if s[0] == act]
        act_, mode, R, D, e = next((s for s in rows if s[1] == "pcm"), rows[0])
        f = R["f"]
        ax = axs[0, j]
        for l in R["levels"]:
            ax.semilogx(f, e["levels"][str(l)]["resp_db"], color=cols[l], label=f"{l} dB")
        ax.set_title(f"{ACT[act]['label']}\nresponse ({mode}, |Z,Y,X| velocity)")
        ax.set_ylabel("dB re 1 mm/s (peak)")
        ax.grid(True, which="both", alpha=.3)
        ax.legend(fontsize=8)
        ax = axs[1, j]
        for l in R["levels"]:
            ax.semilogx(f, e["levels"][str(l)]["eq_db"], color=cols[l], label=f"{l} dB")
        ax.set_title(f"EQ (cut-only, flat velocity, max cut {MAX_CUT_DB:.0f} dB)")
        ax.set_ylabel("EQ gain dB")
        ax.set_xlabel("Hz")
        ax.set_ylim(-MAX_CUT_DB - 3, 3)
        ax.grid(True, which="both", alpha=.3)
    fig.tight_layout()
    for ext in ("png", "pdf"):
        fig.savefig(OUT / f"eq_curves.{ext}", dpi=130)
    plt.close(fig)

    # 2) per-axis response at -12 dB (direction)
    fig, axs = plt.subplots(1, 3, figsize=(16, 4.5), sharey=True)
    acol = {"Z": "#d62728", "Y": "#2ca02c", "X": "#1f77b4"}
    for j, act in enumerate(ACT):
        rows = [s for s in summary if s[0] == act]
        _, mode, R, _, _ = next((s for s in rows if s[1] == "pcm"), rows[0])
        l = -12
        for a in AXES:
            axs[j].semilogx(R["f"], db(R["axes"][a][l]), color=acol[a],
                            label={"Z": "Z normal", "Y": "Y up/down", "X": "X left/right"}[a])
        axs[j].set_title(f"{ACT[act]['label']}: axes at {l} dB ({mode})")
        axs[j].grid(True, which="both", alpha=.3)
        axs[j].set_xlabel("Hz")
        axs[j].legend(fontsize=8)
    axs[0].set_ylabel("dB re 1 mm/s (peak)")
    fig.tight_layout()
    for ext in ("png", "pdf"):
        fig.savefig(OUT / f"axes.{ext}", dpi=130)
    plt.close(fig)

    # 3) THD per level
    fig, axs = plt.subplots(1, 3, figsize=(16, 4.5), sharey=True)
    for j, act in enumerate(ACT):
        rows = [s for s in summary if s[0] == act]
        _, mode, R, D, _ = next((s for s in rows if s[1] == "pcm"), rows[0])
        for l in R["levels"]:
            axs[j].loglog(D["f"], D["thd"][l], color=cols[l], marker=".", ms=3, lw=1, label=f"{l} dB")
        axs[j].axhline(THD_LIMIT, color="k", ls="--", lw=.8)
        axs[j].set_title(f"{ACT[act]['label']}: THD ({mode})")
        axs[j].grid(True, which="both", alpha=.3)
        axs[j].set_xlabel("Hz")
        axs[j].legend(fontsize=8)
    axs[0].set_ylabel("THD % (H2–H5, all axes)")
    axs[0].set_ylim(0.1, 500)
    fig.tight_layout()
    for ext in ("png", "pdf"):
        fig.savefig(OUT / f"thd.{ext}", dpi=130)
    plt.close(fig)


def bands(f, onset, level):
    """frequency ranges where onset ≤ level (distorts at or below this level)."""
    out, start, prev = [], None, None
    for fz, o in zip(f, onset):
        hit = o is not None and o <= level
        if hit and start is None:
            start = fz
        if not hit and start is not None:
            out.append((start, prev))
            start = None
        prev = fz
    if start is not None:
        out.append((start, prev))
    return ", ".join(f"{a:.0f}–{b:.0f}" if a != b else f"{a:.0f}" for a, b in out) or "–"


def report(summary):
    print(f"{'actuator':10} {'mode':4} {'lvl':>4} {'peak Hz':>8} {'dom':>4} {'flat dB':>8} {'flat band Hz':>14}  level-driven THD>{THD_LIMIT:.0f} % at Hz")
    for act, mode, R, D, e in summary:
        for l in R["levels"]:
            L = e["levels"][str(l)]
            fb = "–" if not L["flat_band_hz"] else f"{L['flat_band_hz'][0]:.0f}–{L['flat_band_hz'][1]:.0f}"
            print(f"{act:10} {mode:4} {l:>4} {L['peak_hz']:>8} {L['dominant_axis']:>4} {L['flat_level_db']:>8} {fb:>14}  "
                  f"{bands(D['f'], D['onset'], l)}")
        base = [None if not b else R["levels"][0] for b in D["baseline"]]
        print(f"{'':10} THD>{THD_LIMIT:.0f} % already at {R['levels'][0]} dB (harmonics on resonance): {bands(D['f'], base, R['levels'][0])}")
        print(f"{'':10} last step gain median {e['last_step_gain_db']['median']} dB (nominal {e['last_step_gain_db']['nominal']})")


if __name__ == "__main__":
    main()

"""Tables, the chart and the file behind the web page, from results/snr.npz. Run: python src/report.py"""
import csv, json
import numpy as np, matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from scene import BUILD, ROOT

OUT, BANDS = ROOT / "results", ("3.5", "12.7", "28")
Z, C = np.load(OUT / "snr.npz"), np.load(BUILD / "cells.npz"); walk = C["sidewalk"]
PAIRS = [("box", "street"), ("box + trees", "street"), ("box", "street, no trees"), ("street, no trees", "street"), ("box", "building shapes only"),
         ("box, no scattering", "street, no scattering"), ("box", "street, stock tree shapes"), ("box", "box, other rays"), ("street", "street, other rays")]

rows = []
for a, b in PAIRS:
    for f in BANDS:
        A, B = Z[f"{a}@{f}"], Z[f"{b}@{f}"]; d = B - A
        rows.append(dict(a=a, b=b, ghz=f, median_a_db=round(float(np.median(A)), 1), median_b_db=round(float(np.median(B)), 1), median_gap_db=round(float(np.median(abs(d))), 2), p90_gap_db=round(float(np.percentile(abs(d), 90)), 1),
                         sidewalk_over_6db_pct=round(float((abs(d[walk]) > 6).mean() * 100), 1), sidewalk_weaker_by_6db_pct=round(float((d[walk] < -6).mean() * 100), 1), no_signal_a=int((A < 0).sum()), no_signal_b=int((B < 0).sum())))
        print(" | ".join(str(v) for v in rows[-1].values()))
with open(OUT / "comparisons.csv", "w", newline="") as h: w = csv.DictWriter(h, rows[0].keys()); w.writeheader(); w.writerows(rows)

span = {f: [int(np.floor(np.percentile(np.r_[Z[f"box@{f}"], Z[f"street@{f}"]], 2))), int(np.ceil(np.percentile(np.r_[Z[f"box@{f}"], Z[f"street@{f}"]], 98)))] for f in BANDS}
(OUT / "signal.json").write_text(json.dumps(dict(units="SNR in dB, simulated, 1.5 m above the ground. x along the street, z across it: the corner of each 1 m square", x=C["x"].tolist(), z=C["z"].tolist(), sidewalk=C["sidewalk"].astype(int).tolist(), range=span, over6={r["ghz"]: r["sidewalk_over_6db_pct"] for r in rows if (r["a"], r["b"]) == ("box", "street")},
    snr={f: {k: np.round(Z[f"{k}@{f}"].astype(float), 1).tolist() for k in ("box", "street")} for f in BANDS}), separators=(",", ":")))

# ---- The chart: the same street twice, then the gap
main = next(r for r in rows if (r["a"], r["b"], r["ghz"]) == ("box", "street", "12.7"))
from matplotlib import font_manager
for f in BUILD.glob("Inter-*.ttf"): font_manager.fontManager.addfont(f)          # used if you have it there
plt.rcParams.update({"font.family": "Inter" if any(BUILD.glob("Inter-*.ttf")) else "DejaVu Sans", "font.size": 15}); INK, SOFT = "#111111", "#666666"
def grid(v): g = np.full((24, 132), np.nan); g[C["z"] + 12, C["x"] + 88] = v; return g
fig = plt.figure(figsize=(16, 9), dpi=120, facecolor="white"); A, B = Z["box@12.7"], Z["street@12.7"]; lo, hi = span["12.7"]
fig.text(.045, .925, "Same street. Same antennas. Different answer.", size=33, weight=600, color=INK)
fig.text(.045, .878, f"Simulated 12.7 GHz signal on Elm Street, Somerville. On {main['sidewalk_over_6db_pct']:.0f}% of the sidewalk the two differ by more than 6 dB.", size=17, color=SOFT)
for i, (v, name, note, cm, a, b, unit, ends) in enumerate(((A, "Buildings only", f"Flat concrete blocks. No trees, poles or storefronts.   Median {np.median(A):.0f} dB", "viridis", lo, hi, "SNR", None), (B, "The street in 3D", f"Trees, storefronts, poles and real materials.   Median {np.median(B):.0f} dB", "viridis", lo, hi, "SNR", None),
        (B - A, "The gap", "3D street minus buildings only", LinearSegmentedColormap.from_list("gap", ["#b2182b", "#ef8a62", "#f7f7f7", "#67a9cf", "#2166ac"]), -15, 15, "", ("Weaker", "Stronger")))):
    y = .617 - i * .262; ax = fig.add_axes([.045, y, .80, .205]); im = ax.imshow(grid(v), extent=(-88, 44, 12, -12), cmap=cm, vmin=a, vmax=b, aspect="auto", interpolation="nearest"); ax.set_ylim(10.5, -10.5); ax.set_xticks([]); ax.set_yticks([]); ax.set_facecolor("#ededeb")
    for s in ax.spines.values(): s.set_visible(False)
    fig.text(.045, y + .213, name, size=18, weight=600, color=INK); fig.text(.845, y + .213, note, size=15, color=SOFT, ha="right")
    cb = fig.colorbar(im, cax=fig.add_axes([.868, y, .012, .205])); cb.outline.set_visible(False); cb.ax.tick_params(length=0, labelsize=13, labelcolor=SOFT)
    if ends: cb.set_ticks([-15, 0, 15]); cb.set_ticklabels(["15 dB weaker", "Same", "15 dB stronger"])
    else: t = np.linspace(a, b, 3).round().astype(int); cb.set_ticks(t); cb.set_ticklabels([f"{q} dB" for q in t])
fig.text(.045, .028, "Seen from above, 132 m of street. Antennas are to the right. A simulation in Sionna RT, not a measurement. 3D street: OpenStreet3D, built by Cyvl and contributors (CC BY 4.0).", size=12, color=SOFT)
fig.savefig(ROOT / "media/chart.png"); print("sidewalk over 6 dB", main["sidewalk_over_6db_pct"])

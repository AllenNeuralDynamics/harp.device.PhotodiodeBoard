"""ND-filter linearity of the PhotodiodeBoard analog front end.

Usage: python plot_linearity.py nd_filter_sweep.csv
The TIA output falls as light rises (dark = REF2033 VBIAS, ~1.65 V), so the
signal is V_dark - V. Dark is taken as the mean of the OD >= 3 points.
"""
import sys
import numpy as np
import matplotlib.pyplot as plt

BLUE, INK, MUTED = "#2a78d6", "#0b0b0b", "#52514e"

od, mv = np.loadtxt(sys.argv[1], delimiter=",", skiprows=1, unpack=True)
v_dark = mv[od >= 3].mean()
sig = v_dark - mv                 # photo signal, mV
t = 10.0 ** -od                   # expected relative intensity
use = od <= 2                     # points well above the dark floor

# Log-log fit: log(sig) = slope*log(t) + log(k). Linear sensor -> slope = 1.
slope, logk = np.polyfit(np.log10(t[use]), np.log10(sig[use]), 1)
# Proportional fit sig = k*t (least squares through the origin).
k = np.sum(sig[use] * t[use]) / np.sum(t[use] ** 2)
dev = 100 * (sig - k * t) / (k * t)

print(f"V_dark = {v_dark:.1f} mV, log-log slope = {slope:.3f}, k = {k:.0f} mV")
for o, s, d in zip(od, sig, dev):
    print(f"OD {o:>3}: signal {s:7.1f} mV, deviation from k*T {d:+6.1f} %")

plt.rcParams.update({"font.size": 10, "axes.edgecolor": MUTED,
                     "axes.labelcolor": INK, "xtick.color": MUTED,
                     "ytick.color": MUTED, "axes.spines.top": False,
                     "axes.spines.right": False})
fig, (a, b) = plt.subplots(1, 2, figsize=(11, 4.2), facecolor="#fcfcfb")
for ax in (a, b):
    ax.set_facecolor("#fcfcfb")
    ax.grid(True, color="#e6e5e1", lw=0.8)

tt = np.logspace(-2.2, 0.1, 50)
a.loglog(tt, k * tt, color=MUTED, lw=1.5, ls="--", label="ideal: slope 1")
a.loglog(t[use], sig[use], "o", color=BLUE, ms=8, mec="#fcfcfb", mew=2,
         label="measured")
a.set_xlabel("Relative intensity  T = 10^(-OD)")
a.set_ylabel("Signal  V_dark - V  (mV)")
a.set_title(f"Log-log: fitted slope = {slope:.3f}", color=INK, loc="left")
a.legend(frameon=False)

b.axhline(0, color=MUTED, lw=1)
b.plot(od[use], dev[use], "o-", color=BLUE, lw=2, ms=8, mec="#fcfcfb", mew=2)
for o, d in zip(od[use], dev[use]):
    b.annotate(f"{d:+.0f}%", (o, d), textcoords="offset points",
               xytext=(0, 9), ha="center", color=INK, fontsize=9)
b.set_xlabel("Nominal OD")
b.set_ylabel("Deviation from proportional fit (%)")
b.set_title("Residuals from signal = k·T", color=INK, loc="left")

fig.tight_layout()
fig.savefig("linearity.png", dpi=150, facecolor=fig.get_facecolor())

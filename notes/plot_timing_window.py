"""Illustrates how one averaging window becomes an ADC event and a GPIO26 edge.

Simulated, at the default EventRate of 10 kHz (100 us windows): ADC1 is a
steady reference and the light on ADC0 steps to match it at t = 237 us, with
the front end's 3.9 us time constant.
"""
import numpy as np
import matplotlib.pyplot as plt

BLUE, ORANGE, INK, MUTED, GRID, BG = ("#2a78d6", "#eb6834", "#0b0b0b",
                                      "#52514e", "#e6e5e1", "#fcfcfb")
W, T_CHANGE, TAU, THRESH = 100.0, 237.0, 3.9, 64
REF, START = 2000.0, 1200.0
N_WIN = 5

def adc0(t):
    return np.where(t < T_CHANGE, START,
                    REF - (REF - START) * np.exp(-(t - T_CHANGE) / TAU))

t0 = np.arange(0, N_WIN * W, 4.0)          # ADC0 conversions every 4 us
t1 = t0 + 2.0                               # ADC1 2 us later (round robin)
s0, s1 = adc0(t0), np.full_like(t1, REF)
win = (t0 // W).astype(int)
avg0 = np.array([s0[win == k].mean() for k in range(N_WIN)])
avg1 = np.array([s1[win == k].mean() for k in range(N_WIN)])
diff = np.abs(avg0 - avg1)
equal = diff <= THRESH
mid = np.arange(N_WIN) * W + W / 2
first_eq = int(np.argmax(equal))
pin_t = (first_eq + 1) * W + 3             # end of window + IRQ time

plt.rcParams.update({"font.size": 10, "axes.edgecolor": MUTED,
                     "xtick.color": MUTED, "ytick.color": MUTED,
                     "axes.spines.top": False, "axes.spines.right": False})
fig, (a, b, c) = plt.subplots(3, 1, figsize=(11, 7.6), sharex=True,
                              height_ratios=[3, 1.6, 1.1], facecolor=BG)
for ax in (a, b, c):
    ax.set_facecolor(BG)
    for k in range(N_WIN):
        if k % 2 == 0:
            ax.axvspan(k * W, (k + 1) * W, color="#f0efeb", lw=0, zorder=0)
    ax.axvline(T_CHANGE, color=MUTED, lw=1, ls=":", zorder=1)

for k in range(N_WIN):
    a.text(mid[k], 2130, f"window {k}", ha="center", color=MUTED, fontsize=9)
a.plot(t0, s0, "o", color=BLUE, ms=3, label="ADC0 samples (every 4 µs)")
a.plot(t1, s1, "o", color=ORANGE, ms=3, label="ADC1 samples (every 4 µs)")
for k in range(N_WIN):
    a.hlines(avg0[k], k * W + 2, (k + 1) * W - 2, color=BLUE, lw=2.5)
a.plot(mid, avg0, "D", color=BLUE, ms=8, mec=BG, mew=2,
       label="ADC0 average, sent at window midpoint")
a.annotate(f"window 2 mixes old and new light:\naverage = {avg0[2]:.0f}",
           (mid[2], avg0[2]), xytext=(mid[2] - 95, 1500), color=INK,
           fontsize=9, arrowprops=dict(arrowstyle="->", color=MUTED))
a.annotate("light changes\nt = 237 µs", (T_CHANGE, 1250),
           xytext=(T_CHANGE + 12, 1260), color=INK, fontsize=9)
a.set_ylabel("ADC counts")
a.set_ylim(1100, 2200)
a.legend(loc="lower right", frameon=False, fontsize=9)
a.set_title("One averaging window at EventRate = 10 kHz (100 µs windows)",
            color=INK, loc="left")

b.step(np.r_[np.arange(N_WIN) * W, N_WIN * W], np.r_[diff, diff[-1]],
       where="post", color=BLUE, lw=2)
b.axhline(THRESH, color=ORANGE, lw=1.5, ls="--")
b.text(5, THRESH + 25, f"Threshold = {THRESH}", color=INK, fontsize=9)
b.set_ylabel("|avg0 − avg1|")
b.set_ylim(-40, 900)

gx = [0, pin_t, pin_t, N_WIN * W]
c.plot(gx, [0, 0, 1, 1], color=INK, lw=2, drawstyle="default")
c.annotate("", (pin_t, 0.5), (T_CHANGE, 0.5),
           arrowprops=dict(arrowstyle="<->", color=MUTED))
c.text((T_CHANGE + pin_t) / 2, 0.6, f"{pin_t - T_CHANGE:.0f} µs",
       ha="center", color=INK, fontsize=9)
c.annotate("GPIO26 goes high at the end of the\nfirst 'equal' window. "
           "DigitalOut event\nis timestamped here.", (pin_t, 1),
           xytext=(pin_t + 8, 0.25), color=INK, fontsize=9)
c.set_yticks([0, 1], ["low", "high"])
c.set_ylim(-0.2, 1.3)
c.set_ylabel("GPIO26")
c.set_xlabel("Time (µs)")
c.set_xlim(0, N_WIN * W)

fig.tight_layout()
fig.savefig("timing_window.png", dpi=150, facecolor=BG)
print(dict(avg0=avg0.round(1), diff=diff.round(1), pin_t=pin_t))

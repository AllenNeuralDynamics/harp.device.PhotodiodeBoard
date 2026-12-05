"""Was the slow wave in the ADC stream aliasing or real light?
Data: data/adc_<EventRate>.npy, columns
ADC0, ADC1, one row per window, recorded with record.py against a monitor.

Test: if a fast flicker (e.g. backlight PWM) were aliased by the averaging
windows, its apparent frequency would move when EventRate changes. A real
slow variation stays at the same frequency at every rate.
"""
from pathlib import Path
import numpy as np
import matplotlib.pyplot as plt

HERE = Path(__file__).parent
BLUE, ORANGE, INK, MUTED, GRID, BG = ("#2a78d6", "#eb6834", "#0b0b0b",
                                      "#52514e", "#e6e5e1", "#fcfcfb")
RATES = [2000, 5000, 6250, 10000, 12500, 15625]
HYPOTHETICAL_PWM_HZ = 25_060  # what aliasing of a 25.06 kHz PWM would look like

def load(rate):
    return np.load(HERE / "data" / f"adc_{rate}.npy").astype(float)

def peak_hz(x, rate):
    n = len(x)
    X = np.abs(np.fft.rfft((x - x.mean()) * np.hanning(n), 8 * n))
    f = np.fft.rfftfreq(8 * n, 1 / rate)
    X[f < 2] = 0
    return f[X.argmax()]

def folded(rate):
    return abs(HYPOTHETICAL_PWM_HZ - rate * round(HYPOTHETICAL_PWM_HZ / rate))

measured = [peak_hz(load(r)[:, 0], r) for r in RATES]
for r, m in zip(RATES, measured):
    print(f"EventRate {r:6d} Hz: strongest wave at {m:6.2f} Hz")

plt.rcParams.update({"font.size": 10, "axes.edgecolor": MUTED,
                     "xtick.color": MUTED, "ytick.color": MUTED,
                     "axes.spines.top": False, "axes.spines.right": False})
fig, (a, b, c) = plt.subplots(1, 3, figsize=(15, 4.4), facecolor=BG)
for ax in (a, b, c):
    ax.set_facecolor(BG)
    ax.grid(True, color=GRID, lw=0.8)

# 1. Measured frequency vs EventRate, against the aliasing prediction.
a.plot(RATES, [folded(r) for r in RATES], "o--", color=MUTED, ms=7,
       label=f"if it were a {HYPOTHETICAL_PWM_HZ/1000:.2f} kHz PWM, aliased")
a.plot(RATES, measured, "o-", color=BLUE, lw=2, ms=8, mec=BG, mew=2,
       label="measured (ADC0)")
a.set_xlabel("EventRate (Hz)")
a.set_ylabel("Frequency of the slow wave (Hz)")
a.set_yscale("log")
a.set_title("Wave stays at 60 Hz at every rate", color=INK, loc="left")
a.legend(frameon=False, fontsize=9)

# 2. Spectrum at 10 kHz.
x = load(10000)
for ch, col in ((0, BLUE), (1, ORANGE)):
    s = x[:, ch] - x[:, ch].mean()
    n = len(s)
    X = 2 * np.abs(np.fft.rfft(s * np.hanning(n))) / np.hanning(n).sum()
    f = np.fft.rfftfreq(n, 1e-4)
    keep = (f > 5) & (f < 400)
    b.plot(f[keep], X[keep], color=col, lw=1.2, label=f"ADC{ch}")
b.set_xticks([15, 30, 60, 120, 180, 240, 300, 360])
b.tick_params(axis="x", labelsize=8)
b.set_xlabel("Frequency (Hz)")
b.set_ylabel("Amplitude (counts)")
b.set_title("Spectrum at 10 kHz: 60 Hz and harmonics", color=INK, loc="left")
b.legend(frameon=False)

# 3. One 60 Hz cycle, averaged over 3 s (folding).
t = np.arange(len(x)) / 10000
f0 = 60.029
ph = (t * f0) % 1
idx = np.minimum((ph * 100).astype(int), 99)
ms = np.arange(100) / 100 / f0 * 1e3
for ch, col in ((0, BLUE), (1, ORANGE)):
    m = np.array([x[idx == k, ch].mean() for k in range(100)])
    c.plot(ms, (m - m.mean()) * 3300 / 4096, color=col, lw=2, label=f"ADC{ch}")
c.set_xlabel(f"Time within one cycle (ms), period {1e3/f0:.2f} ms")
c.set_ylabel("Deviation from mean (mV)")
c.set_title("Average shape of one cycle", color=INK, loc="left")
c.legend(frameon=False)

fig.tight_layout()
fig.savefig(HERE / "monitor_flicker.png", dpi=150, facecolor=BG)

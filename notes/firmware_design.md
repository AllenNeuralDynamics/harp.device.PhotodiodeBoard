# PhotodiodeBoard firmware 0.1.0: how it works and why

This document covers the firmware in `firmware/src/main.cpp` and the register
map in `device.yml`. It also covers the ND-filter linearity measurement and the
open noise question.

Status: 0.1.0 compiles cleanly (pico-sdk 2.3.1, arm-none-eabi-gcc 15.2), and
`device.yml` parses with `harp.device.schema`. **It has not been run on a
board yet.** See [Verification status](#verification-status).

## 1. Signal chain

| Stage | Part | What it does |
|---|---|---|
| Photodiode | BPW21R (×2) | Converts light to current. |
| Transimpedance amplifier | AD8656, 390 kΩ ∥ 10 pF feedback | Converts current to voltage. τ = 390 kΩ × 10 pF = 3.9 µs, so the bandwidth is 1/(2π·3.9 µs) ≈ 41 kHz and the 10–90% rise time is 2.2τ ≈ 8.6 µs. |
| Bias / reference | REF2033 | Provides the 3.3 V ADC reference and the 1.65 V bias. In the dark, the output sits at the bias. |
| ADC | RP2040, 12-bit | ADC0 = GPIO27 (input 1), ADC1 = GPIO28 (input 2). |
| Digital output | GPIO26 (net `DigitalOut`) | High when the two channels are equal. |

The output is **inverted**: more light gives a *lower* voltage. Dark is
≈1.66 V (≈2060 counts) and full light at the bench source was ≈0.53 V.

## 2. Sampling and averaging

### What the firmware does
1. The ADC free-runs **round-robin** over inputs 1 and 2 at its maximum rate:
   48 MHz / 96 cycles = **500 kS/s total, 250 kS/s per channel**. The ADC0 and
   ADC1 samples alternate, 2 µs apart.
2. Two DMA channels take turns ("ping-pong") moving samples from the ADC FIFO
   into two buffers. While one buffer fills, the other is processed. The CPU
   never polls the ADC.
3. Each buffer holds one **averaging window** of N samples per channel:
   N = 250 000 / EventRate. At the default 10 kHz that is N = 25, a 100 µs
   window.
4. When a window completes, the DMA interrupt:
   - averages each channel (rounded, 0–4095),
   - computes |ADC0 − ADC1| and sets GPIO26 (see section 4),
   - queues the result for the main loop.
5. The main loop sends an `ADC` event for every window, and a `DigitalOut`
   event when the pin changed. Events are sent only in Active mode and when
   replies are not muted. Sampling and GPIO26 keep running in Standby.

### Why sample this fast
- **Bandwidth.** The analog front end passes signals up to ≈41 kHz. 250 kS/s
  per channel is 6× that, so the ADC captures everything the circuit can pass.
- **Noise.** Averaging N independent samples divides random noise by √N.
  Variance of a mean is σ²/N, so the standard deviation is σ/√N. This only
  holds for random, uncorrelated noise. Periodic interference, such as light
  flicker, does not average out this way (see section 7).
- **Resolution.** Averaging also gains resolution past the ADC's ENOB: each 4×
  more samples adds about 1 bit, so a 12-bit average is worth keeping. That is
  why `ADC` is U16, not U8. See Silicon Labs AN118 or Microchip AVR121
  (oversampling and averaging) for the derivation.

### Choosing EventRate
The trade-off is between noise and timing resolution:

| EventRate | Window | N per channel | Noise ÷ √N | USB load (ADC events) |
|---|---|---|---|---|
| 1 kHz | 1 ms | 250 | 15.8 | 16 kB/s |
| 5 kHz | 200 µs | 50 | 7.1 | 80 kB/s |
| **10 kHz (default)** | **100 µs** | **25** | **5.0** | **160 kB/s** |
| 25 kHz (max) | 40 µs | 10 | 3.2 | 400 kB/s |

Each ADC event is 16 bytes: 5 header, 6 timestamp, 4 payload and 1 checksum.
USB full-speed CDC realistically carries a few hundred kB/s, and core.pico
flushes USB after every message, so **25 kHz may drop windows**. The firmware
keeps sampling correctly and drops whole windows rather than corrupting
timestamps. Check the host-side event rate at the rate you plan to use.

EventRate must divide 250 000 evenly, so every window holds a whole number of
samples and the timestamps stay exact. Valid values include 100, 125, 200,
250, 400, 500, 625, 1000, 1250, 2000, 2500, 5000, 6250, 10000, 12500 and
25000 Hz. Any other value gets a WRITE_ERROR and the rate is unchanged.

## 3. Registers (`device.yml`)

| Addr | Name | Type | Access | Default | Notes |
|---|---|---|---|---|---|
| 32 | `ADC` | U16[2] | Event | – | `ADC0`, `ADC1`: window averages, 0–4095. Volts = counts × 3.3 / 4096. |
| 33 | `EventRate` | U16 | Write | 10000 | Hz. Sets both the ADC event rate and the GPIO26 update rate. Writing it restarts sampling. |
| 34 | `Threshold` | U16 | Write | 64 | Counts (64 ≈ 52 mV). "Equal" means \|ADC0 − ADC1\| ≤ Threshold. |
| 35 | `DigitalOut` | U8 | Event | – | Mirrors GPIO26: 1 = equal. Sent when it changes. Can also be read. |

`firmwareVersion` is now `"0.1.0"`, because the register map changed. A
RESET_DEV write restores every default.

## 4. GPIO26 "equal" output

- **The rule.** GPIO26 goes **high when |ADC0 − ADC1| ≤ Threshold**. The
  absolute value means neither channel is "the reference": either one can be
  brighter.
- **Both dark counts as equal.** Both channels sit at the bias, so the pin is
  high in the dark. This is intended.
- **Hysteresis.** Once high, the pin stays high until the difference exceeds
  Threshold + 8 counts. This keeps noise from toggling the pin (and flooding
  `DigitalOut` events) when the difference sits right at the threshold. The
  band is `EQUAL_HYSTERESIS_COUNTS` in `config.h`.
- **Update rate.** The pin updates once per window, at the same rate as the
  ADC events.

## 5. Timing: what a timestamp means

![Averaging window timing](timing_window.png)

*Simulated at 10 kHz. ADC1 holds steady and the light on ADC0 steps to match
it at 237 µs. Regenerate with `python notes/plot_timing_window.py`.*

- **`ADC` event timestamp = the middle of its window.** An average represents
  the whole window, and the midpoint is its best single time. Timestamps come
  from a sample counter (start time + window index × window length), so they
  are evenly spaced with no jitter. The ADC and the timer run from the same
  crystal, so they don't drift apart.
- **Harp timestamps have 32 µs resolution.** The protocol's microsecond field
  counts in 32 µs steps, so the 100 µs window midpoints reach the host
  rounded down to multiples of 32 µs. On the bench, consecutive ADC events
  are 96 or 128 µs apart, averaging 100 µs. The firmware's own timing is
  exact, so the host can recover exact window times: take the first event's
  time and add n × window for the n-th event. This 32 µs step also applies to
  the DigitalOut timestamp.
- **A window that straddles a change holds a mix.** In the figure, window 2 is
  ~43% old light and ~57% new light, so its average lands in between (1657).
- **`DigitalOut` event timestamp = when GPIO26 actually switched.** That is the
  end of the first "equal" window plus the interrupt's run time (a few µs).
  The event mirrors the pin, so it lines up with anything else that records
  GPIO26.
- **Delay from light change to pin edge: between 1 and 2 windows (100–200 µs at
  10 kHz).** Add the ≈4–9 µs analog rise. If the change falls early in a
  window, that window is already "equal" and the pin moves at its end. If the
  change falls later, that window is mixed, and the pin moves at the end of the
  next one. In the figure the delay is 166 µs.
- **Getting better than one window of precision from the ADC stream.** Use the
  mixed window. The fraction of new light in it is
  f = (avg_mixed − old) / (new − old), and the change happened at about
  window_end − f × window. In the figure: f = (1657 − 1200) / 800 = 0.57, so
  the change was at ≈ 300 − 57 = 243 µs. The true value is 237 µs, plus the
  analog rise. How precise this is depends on noise. Shortening the window
  (raising EventRate) narrows the pin's delay range directly.

## 6. Linearity (ND-filter sweep)

**Method.** The board was placed in front of a constant light source. ND
filters were changed in the path and the TIA output was read on an
oscilloscope. Data: [`linearity/nd_filter_sweep.csv`](linearity/nd_filter_sweep.csv).
Analysis: [`linearity/plot_linearity.py`](linearity/plot_linearity.py).

**Analysis steps.**
1. Signal = V_dark − V, because the output falls with light. V_dark = mean of
   the OD 3 and OD 4 readings = 1661.5 mV.
2. Expected relative intensity: T = 10^(−OD).
3. Fit log(signal) against log(T). A linear sensor has slope 1.
4. Fit signal = k·T, and plot each point's deviation from the fit.

![Linearity](linearity/linearity.png)

| OD | V (mV) | Signal (mV) | Deviation from k·T |
|---|---|---|---|
| 0 | 530 | 1131.5 | −5.2 % |
| 0.1 | 659 | 1002.5 | +5.7 % |
| 0.2 | 903 | 758.5 | +0.7 % |
| 0.3 | 1047 | 614.5 | +2.7 % |
| 0.4 | 1180 | 481.5 | +1.3 % |
| 0.5 | 1274 | 387.5 | +2.6 % |
| 0.8 | 1461 | 200.5 | +5.9 % |
| 1 | 1532 | 129.5 | +8.5 % |
| 2 | 1652 | 9.5 | (below noise) |
| 3, 4 | 1661, 1662 | ≈0 | dark floor |

**Result.**
- Log-log slope = **1.041** (ideal 1.000). k = 1194 mV.
- Residuals are within **±8.5 %** from OD 0 to OD 1. They scatter rather than
  bend, which is consistent with nominal ND tolerances (often ±5 % or more,
  and wavelength-dependent) and with reading a noisy trace by eye. There is no
  sign of compression in the front end.
- OD 2 (9.5 mV of signal) is smaller than the 40 mV noise, so its −20 % means
  nothing.
- Full light used only 1.13 V of the 1.65 V available swing.

**To tighten the result:**
- Measure each filter's real transmission with a power meter and use that
  instead of the nominal OD.
- Use the scope's mean measurement, or read through the firmware's averaged
  `ADC` stream.
- Add points between OD 1 and OD 2 to find where the noise floor starts.

## 7. Open issue: 40 mV of noise on the analog line

The scope shows **+3/−0 counts at 8 bits** (≈40 mV, one-sided) on the TIA
output. The circuit's own noise should be far smaller:

| Source | Estimate |
|---|---|
| Thermal noise of 390 kΩ over the ≈64 kHz noise bandwidth | ≈20 µV rms |
| Shot noise of the 2.9 µA photocurrent | ≈95 µV |
| AD8656 voltage noise × noise gain (≈1 + 580 pF / 10 pF) | tens of µV |

The amplifier is also stable: it needs C_f ≥ √(C_in / (2π R_f GBW)) ≈ 2.9 pF,
and C_f is 10 pF. So the 40 mV is **interference, ≈400× above the intrinsic
noise**. Because the excursions are one-sided toward higher voltage (= less
light), dips in the light source are a prime suspect. PWM-dimmed LEDs and
monitor backlights do this.

Tests, in order:
1. **Cover the photodiode completely.** If the noise disappears, it's optical
   (the light source). If it stays, it's electrical.
2. **Measure the noise frequency** with the scope's FFT:
   - 100/120 Hz: room lighting
   - hundreds of Hz to tens of kHz: PWM (LED drivers, backlights)
   - 1 kHz: USB or firmware activity
   - hundreds of kHz: a switching regulator
3. **Hold the RP2040 in reset** (BOOTSEL held, or RUN tied to ground). If the
   noise goes away, it's ADC sampling spikes or digital noise from the chip.
4. **Power from a battery or a USB isolator**, and probe +3.3VADC and VBIAS
   directly. Noise on VBIAS appears one-for-one at the output.
5. **Rule out the probe:** use a spring-tip ground and the 20 MHz bandwidth
   limit.

If the noise is optical flicker, averaging leaves a slowly drifting offset
unless the window is a whole number of flicker periods. Fix it at the source
or pick EventRate to match.

## 8. Design decisions

| Decision | Why |
|---|---|
| Free-running round-robin ADC + ping-pong DMA | Gets the full 500 kS/s with no CPU polling, and gives exact sample timing. |
| One window → one ADC event → one GPIO26 update | Keeps the event rate and the pin rate identical, as requested. |
| EventRate register, default 10 kHz | Timestamping a visual stimulus needs faster than 1 kHz. 10 kHz keeps 5× noise reduction and fits USB. |
| EventRate must divide 250 000 | Whole samples per window, so timestamps stay exact. |
| `ADC` as U16, 0–4095 | Averaging gives more than the 8.5-bit ENOB of a single conversion. Bits 8–11 are real information. |
| No zeroing of low bits | Masking only rounds the noise. It moves readings in steps of 4 counts, biases them low, and destroys the sub-count information averaging needs. |
| Average and GPIO decision done in the DMA interrupt | The pin's latency doesn't depend on USB traffic in the main loop. |
| \|ADC0 − ADC1\| with hysteresis | Either channel can be the reference, and the pin doesn't chatter at the threshold. |
| ADC timestamp = window midpoint; DigitalOut timestamp = pin switch time | The ADC value represents the whole window. The DigitalOut event mirrors the physical pin. |
| Sampling continues in Standby | GPIO26 works whether or not the host is streaming. |

## 9. Build, flash and test

```bash
cd firmware/build
cmake .. && ninja        # or build from the VS Code Pico extension
```

- **Flash:** copy `firmware/build/photodiode_board.uf2` to the RPI-RP2 drive.
  Hold BOOTSEL while plugging in, or write UPDATE_FIRMWARE to the ResetDevice
  register.
- **Bench test:**

```bash
uv run software/test_adc_stream.py COM3
```

The test checks identity, that EventRate defaults to 10 kHz, the event rate at
10 kHz and 1 kHz, the DigitalOut events, and that Standby is silent.

## Verification status

| Item | Status |
|---|---|
| Firmware 0.1.0 compiles with no warnings; UF2 produced | done |
| `interface_hash` = SHA-1 of `device.yml` | done |
| `device.yml` parses; all four registers present | done |
| Test script updated; syntax checked | done |
| Board identity: WhoAmI 1412, FW 0.1, defaults 10 kHz / 64 | **bench 2026-11-20** |
| 10 kHz: 50 007 events in 5 s (10 001 Hz), mean spacing 100.0 µs | **bench 2026-11-20** |
| 1 kHz after writing EventRate: 1000.4 Hz, mean spacing 1.000 ms | **bench 2026-11-20** |
| No events in Standby | **bench 2026-11-20** |
| EventRate 3000 and 50, and Threshold 5000, rejected with WRITE_ERROR; values unchanged | **bench 2026-11-20** |
| DigitalOut reads 1 with both channels dark (2043 / 2042 counts) | **bench 2026-11-20** |
| GPIO26 and DigitalOut events toggle when the light differs (check on a scope) | **not yet**: needs one photodiode lit |
| DigitalOut event timestamps match the GPIO26 edge | **not yet** |
| Highest EventRate with no dropped windows (one 192 µs gap seen at 10 kHz) | **not yet** |

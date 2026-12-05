#ifndef CONFIG_H
#define CONFIG_H

#define UART_TX_PIN (0)
#define HARP_SYNC_RX_PIN (5)
#define HARP_CORE_LED_PIN (25)

#define HARP_DEVICE_ID (1412)
#define HARP_DEVICE_NAME "PhotodiodeBoard"

#define HW_VERSION_MAJOR (0)
#define HW_VERSION_MINOR (0)
#define HW_VERSION_PATCH (0)

#define FW_VERSION_MAJOR (0)
#define FW_VERSION_MINOR (1)
#define FW_VERSION_PATCH (0)

// Photodiode inputs, named by board signal (ADC0/ADC1 in device.yml).
// RP2040 ADC input N is fixed to GPIO 26 + N, so these are hardware
// ADC inputs 1 and 2.
#define ADC0_PIN (27)
#define ADC1_PIN (28)
#define ADC0_INPUT (ADC0_PIN - 26)
#define ADC1_INPUT (ADC1_PIN - 26)
#define ADC_CHANNEL_COUNT (2)

// "Channels equal" output (board net DigitalOut). GPIO26 is ADC input 0,
// which is unused, so it is free as a digital output.
#define DIGITAL_OUT_PIN (26)

// The ADC free-runs round-robin over both inputs at its maximum rate:
// 48 MHz ADC clock / 96 cycles = 500 kS/s total, 250 kS/s per channel.
#define ADC_CONVERSION_US (2)
#define PER_CHANNEL_RATE_HZ (250'000)

// EventRate register limits (Hz). The rate must divide PER_CHANNEL_RATE_HZ
// so every window holds a whole number of samples.
#define EVENT_RATE_DEFAULT_HZ (10'000)
#define EVENT_RATE_MIN_HZ (100)
#define EVENT_RATE_MAX_HZ (25'000)

// Threshold register default and the hysteresis band, both in averaged
// 12-bit counts (1 count = 0.806 mV). DigitalOut goes high at
// |ADC0 - ADC1| <= Threshold and low again at > Threshold + hysteresis.
#define THRESHOLD_DEFAULT_COUNTS (64)
#define THRESHOLD_MAX_COUNTS (4095)
#define EQUAL_HYSTERESIS_COUNTS (8)

#endif // CONFIG_H

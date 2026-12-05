# /// script
# dependencies = ["harp-serial", "harp-device", "numpy"]
# ///
import sys, time
from pathlib import Path
import numpy as np
from harp import serial
from harp.device import core, schema
sys.path.insert(0, "software")
from test_adc_stream import set_op_mode, Collector

out = Path(sys.argv[1])
dev = schema.create_device_module(Path("device.yml").read_bytes())
with serial.open_device(dev, port="COM7") as d:
    for rate in (10000, 12500, 6250, 15625, 5000, 2000):
        d.write(dev.EventRate, rate)
        adc = Collector()
        with d.subscribe(dev.ADC, adc):
            set_op_mode(d, core.OperationMode.ACTIVE)
            time.sleep(3.0)
            set_op_mode(d, core.OperationMode.STANDBY)
            time.sleep(0.2)
        ev = adc.take()
        a = np.array([[int(p.adc0), int(p.adc1)] for _, p in ev])
        np.save(out / f"adc_{rate}.npy", a)
        print(rate, len(a), "ch0 mean/min/max", a[:,0].mean().round(1), a[:,0].min(), a[:,0].max(),
              "ch1", a[:,1].mean().round(1), a[:,1].min(), a[:,1].max())
    d.write(dev.EventRate, 10000)

"""
Pi Energy Clamp
===============
Measures how much electricity something is using WITHOUT touching any
wire, using a clip-on current transformer, and sends readings to meow
meow scratch.

The clamp never makes electrical contact. Current flowing through a
cable creates a magnetic field around it, and that field induces a
small current in the clamp's coil. You are measuring the field, not
the electricity.

READ THE README BEFORE BUILDING. The clamp itself is safe, but it has
to go around a single insulated conductor -- and getting to one is
where people put themselves in danger. Never open a consumer unit.

Mains current is ALTERNATING, so this needs two things a DC sensor
doesn't: a bias circuit (the ADC cannot read negative voltages) and an
RMS calculation (an average would come out as zero).

Setup:
  pip install -r requirements.txt
  export MEOW_API_KEY="your-key"
  python energy_clamp.py
"""

# --- Imports ---
import os
import sys
import time
import math
from datetime import datetime, timezone

import board
import busio
import adafruit_ads1x15.ads1115 as ADS
from adafruit_ads1x15.analog_in import AnalogIn

from meow_sdk import Meow, MeowError, AuthError, RateLimitError

# --- Configuration ---

API_KEY = os.environ.get("MEOW_API_KEY")
if not API_KEY:
    print("Set MEOW_API_KEY environment variable")
    sys.exit(1)

APP = "pi-energy-clamp"
ENDPOINT = "usage"

# --- YOUR CLAMP ---
# The clamp's rating, printed on its label. An SCT-013-030 is rated for
# 30 amps and outputs 1 volt at that current.
CLAMP_MAX_AMPS = 30.0
CLAMP_MAX_VOLTS = 1.0

# --- YOUR SUPPLY ---
# Mains voltage where you live. We cannot measure this safely, so it is
# assumed -- 230 V in the UK, Europe and Australia; 120 V in the US.
# See the README on why this makes the result an ESTIMATE.
MAINS_VOLTAGE = 230.0

# Mains frequency, used to work out how long to sample for.
MAINS_HZ = 50  # 50 in most of the world, 60 in the Americas

# ------------------------------------------------------------------

INTERVAL = 60

# How many complete mains cycles to measure each time. More cycles give
# a steadier figure. 20 cycles at 50 Hz is 0.4 seconds.
CYCLES_TO_SAMPLE = 20

# Readings below this are treated as nothing. A clamp on a cable with no
# current still picks up a little electrical noise, and without this
# floor an empty house would appear to use a few watts forever.
NOISE_FLOOR_AMPS = 0.08

# What a unit of electricity costs you.
COST_PER_KWH = 0.30


def measure_rms_amps(channel, bias_volts):
    """Measure the current, in amps, by sampling a burst of mains cycles.

    Alternating current swings positive and negative fifty times a
    second. Its plain average is zero -- the positive and negative
    halves cancel exactly -- so averaging tells you nothing at all.

    RMS (Root Mean Square) fixes that by SQUARING each sample first.
    Squaring makes every value positive, so nothing cancels. Then we
    take the mean, then the square root to undo the squaring.

    RMS is the standard way of describing AC because it gives the
    equivalent steady DC value -- the amount of DC that would heat a
    resistor by the same amount.
    """
    duration = CYCLES_TO_SAMPLE / MAINS_HZ

    squares_total = 0.0
    count = 0
    deadline = time.time() + duration

    while time.time() < deadline:
        # Subtract the bias to recover the real waveform. The circuit
        # lifts everything up so the negative half is still a positive
        # voltage the ADC can read -- see the README.
        offset = channel.voltage - bias_volts
        squares_total += offset * offset
        count += 1

    if count == 0:
        return 0.0

    # Mean of the squares, then the square root.
    rms_volts = math.sqrt(squares_total / count)

    # Scale from volts at the ADC to amps in the cable, using the
    # clamp's rating.
    amps = rms_volts * (CLAMP_MAX_AMPS / CLAMP_MAX_VOLTS)

    if amps < NOISE_FLOOR_AMPS:
        return 0.0
    return amps


def find_bias(channel):
    """Measure the circuit's resting midpoint voltage.

    Rather than assuming the bias divider sits exactly halfway, we
    measure where the signal actually rests. Resistor tolerances mean
    the real midpoint is never quite the theoretical one, and an error
    here would show up as phantom current.
    """
    print("Measuring the bias midpoint...")
    total = 0.0
    count = 0
    deadline = time.time() + 1.0
    while time.time() < deadline:
        total += channel.voltage
        count += 1
    bias = total / count
    print(f"Bias midpoint: {bias:.4f} V\n")
    return bias


def main():
    i2c = busio.I2C(board.SCL, board.SDA)
    ads = ADS.ADS1115(i2c)
    # Gain 1 gives a +/-4.096 V range, comfortably covering the biased
    # clamp signal.
    ads.gain = 1
    # Fastest sample rate -- we need many samples per mains cycle.
    ads.data_rate = 860

    channel = AnalogIn(ads, ADS.P0)

    bias = find_bias(channel)

    api = Meow(api_key=API_KEY)

    watt_hours = 0.0
    last_time = time.time()

    print("Energy clamp running")
    print(f"Assuming {MAINS_VOLTAGE} V mains at {MAINS_HZ} Hz")
    print("Press Ctrl+C to stop\n")

    try:
        while True:
            amps = measure_rms_amps(channel, bias)

            # Apparent power: volts x amps. Because we assume the voltage
            # rather than measuring it, and cannot see the phase, this is
            # APPARENT power in VA -- see the README on power factor.
            apparent_va = amps * MAINS_VOLTAGE

            now = time.time()
            hours = (now - last_time) / 3600
            watt_hours += apparent_va * hours
            last_time = now
            kwh = watt_hours / 1000

            reading = {
                "amps": round(amps, 3),
                "apparent_power_va": round(apparent_va, 1),
                "session_watt_hours": round(watt_hours, 2),
                "session_cost": round(kwh * COST_PER_KWH, 4),
                "assumed_voltage": MAINS_VOLTAGE,
                "recorded_at": datetime.now(timezone.utc).isoformat(),
            }

            try:
                api.send(APP, ENDPOINT, reading)
                print(f"{amps:6.2f} A   ~{apparent_va:7.1f} VA   "
                      f"(session {watt_hours / 1000:.3f} kWh)")
            except AuthError as e:
                print(f"API key rejected: {e}")
                if e.hint:
                    print(f"Hint: {e.hint}")
                sys.exit(1)
            except RateLimitError as e:
                print(f"Rate limited: {e}")
                time.sleep(60)
            except MeowError as e:
                print(f"Send failed: {e}")
                if e.hint:
                    print(f"Hint: {e.hint}")

            time.sleep(INTERVAL)
    except KeyboardInterrupt:
        print(f"\nSession total: {watt_hours / 1000:.3f} kWh")
        print("Stopped. Goodbye!")


if __name__ == "__main__":
    main()

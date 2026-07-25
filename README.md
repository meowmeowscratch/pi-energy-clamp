# Pi Energy Clamp

Measure how much electricity something uses **without touching a single wire**. A clip-on current
transformer reads the magnetic field around a cable, so there's no electrical contact at all.

This is genuinely one of the most satisfying sensors there is. It's also the one project in this
collection where *where you attach it* matters more than any line of code — so please read the safety
section before buying anything.

## What you'll learn
- How a current transformer measures electricity through insulation
- Why an average of alternating current is always zero, and what **RMS** does about it
- Why an AC signal needs a **bias** circuit before an ADC can read it
- The difference between apparent power and real power, and why this kit reports the former

## What you'll need

### Hardware
- **Raspberry Pi** (any model with GPIO pins)
- **ADS1115 analog-to-digital converter**
- **Clip-on CT sensor (SCT-013-030)** — the version with a **built-in burden resistor** that outputs
  0–1 V. Buy this one; the current-output versions need extra components.
- **2 × 10 kΩ resistors** and **1 × 10 µF capacitor** — the bias circuit
- **Breadboard** and **jumper wires**
- **A safe place to clamp** — see below. This is the part to sort out first.

### Software
- Python 3 (comes pre-installed on your Pi)
- A free meow meow scratch account — sign up at [meowmeowscratch.com](https://meowmeowscratch.com)

---

## ⚠️ Safety: read this first

**The clamp is safe. Getting to a suitable cable is where people get hurt.**

A CT clamp closes around the **outside** of a cable's insulation. It never touches a conductor, never
breaks the circuit, and carries no mains voltage. That part is fine.

The problem is that it must go around a **single** conductor.

### Why a normal appliance lead doesn't work

Clamp around an ordinary two-core flex — a kettle lead, a lamp cable — and you'll read **zero**.

That's not a fault. Live and neutral carry the *same current in opposite directions*, so their
magnetic fields cancel almost perfectly. The clamp sees nothing.

```
   ordinary flex:  [ live → ] [ neutral ← ]   fields cancel → reads 0
   single core:    [ live → ]                 field present → reads current
```

So you need a single insulated conductor. There are three ways to get one, and only two are safe.

### ✅ Safe: a line splitter (recommended for beginners)

A **line splitter** (sometimes "AC line separator") is a ready-made plug-in adapter. The appliance
plugs into it, it plugs into the wall, and it exposes the live conductor separately for exactly this
purpose. No wiring, no tools, nothing exposed.

**This is how you should start.** You can measure any plug-in appliance — fridge, washing machine,
computer, tumble dryer — safely and immediately.

### ✅ Safe: an already-accessible single conductor

Some installations (solar inverters, EV chargers, some sub-boards) have accessible individual
insulated conductors. If one is genuinely reachable without opening anything or removing a cover,
clamping it is fine.

### ❌ Not safe: opening your consumer unit

Whole-house monitoring means clamping the **meter tails** — which in most homes are inside the meter
box or consumer unit.

**Do not open a consumer unit, distribution board, or meter box.** Those enclosures contain
unprotected mains conductors that remain live even with every breaker off. In many countries opening
one is also illegal for anyone who isn't a qualified electrician.

If you want whole-house monitoring: **have an electrician fit the clamp.** It's a fifteen-minute job
for them, and they can leave the sensor lead safely outside the enclosure for you to plug in.

### Never

- Never cut, strip, or modify a mains cable
- Never clamp around a bare or damaged conductor
- Never work on anything mains-related while it's energised
- Never leave a breadboard circuit connected to anything mains-adjacent unattended

The Pi side of this project runs at 3.3 V and is completely safe. Keep it that way.

---

## Wiring diagram

Everything here is low voltage. The clamp's 3.5 mm plug carries only its small induced signal.

```
   CT clamp (3.5mm socket)
        tip ────────────┬──────────────► ADS1115 A0
                        │
        sleeve ─────────┼──────┐
                        │      │
              ┌─────────┴──┐   │
              │   10 kΩ    │   │
   3.3V ──────┤            ├───┴──────► bias midpoint (~1.65 V)
              │   10 kΩ    │   │
   GND  ──────┤            │   │
              └────────────┘   │
                               │
                     10 µF ────┘  (midpoint to ground)

   ADS1115                        Raspberry Pi
  ┌─────────┐
  │  VDD    ├──────────────────── Pin 1  (3.3V)
  │  GND    ├──────────────────── Pin 6  (Ground)
  │  SCL    ├──────────────────── Pin 5  (GPIO3 / SCL)
  │  SDA    ├──────────────────── Pin 3  (GPIO2 / SDA)
  │  A0     ├──── clamp tip + bias midpoint
  └─────────┘
```

| Connection | Why |
|---|---|
| Two 10 kΩ resistors between 3.3V and GND | Creates a 1.65 V midpoint |
| Clamp connected across the midpoint | Its signal now swings *around* 1.65 V |
| 10 µF capacitor midpoint → ground | Steadies the midpoint against noise |
| ADS1115 A0 | Reads the biased signal |

### Why the bias circuit is essential

The clamp produces **alternating** current — its output swings positive *and negative*, fifty times a
second.

The ADS1115 cannot read below 0 V. Connect the clamp directly and you'd lose the entire negative half
of every cycle, halving your reading and distorting the shape.

The two resistors create a **1.65 V midpoint**, and the clamp's signal rides on top of it. Now the
full swing — say ±0.5 V — lands between 1.15 V and 2.15 V, entirely inside what the ADC can read.

```
   without bias:        with bias:
    +0.5 ─╮ ╭─           2.15 ─╮ ╭─
       0 ─┼─┼─           1.65 ─┼─┼─   ← everything readable
    −0.5 ─╯ ╰─  ← lost   1.15 ─╯ ╰─
```

The code measures the actual midpoint at startup rather than assuming 1.65 V, because resistor
tolerances shift it slightly and any error there shows up as phantom current.

## Step-by-step setup

### 1. Turn on I2C

```bash
sudo raspi-config
```

**Interface Options** → **I2C** → **Yes**, then `sudo reboot`. Check with `i2cdetect -y 1` for `48`.

### 2. Build the bias circuit and wire it up

All low voltage, Pi powered off. **Don't attach the clamp to anything mains yet.**

### 3. Install the required libraries

```bash
pip install -r requirements.txt
```

**pip** is Python's installer. This fetches **`meow-sdk`** and **`adafruit-circuitpython-ads1x15`**.

### 4. Get your API key

Sign up at [meowmeowscratch.com](https://meowmeowscratch.com), open account settings, copy your key.

> **Which kind of key should you use?** A **platform token** works across every app you own; an **app
> API key** works for one app only. For a Pi left running, use an **app API key**.

### 5. Set your API key

```bash
export MEOW_API_KEY="your-key-here"
```

### 6. Set your clamp and supply details

In `energy_clamp.py`:

```python
CLAMP_MAX_AMPS = 30.0    # from the clamp's label
CLAMP_MAX_VOLTS = 1.0    # 1 V output at full rating
MAINS_VOLTAGE = 230.0    # 230 in UK/EU/AU, 120 in US
MAINS_HZ = 50            # 50 most places, 60 in the Americas
```

### 7. Test it with nothing attached

Run it with the clamp closed around nothing. You should read near zero. If not, your bias circuit
needs checking — sort that out before going near an appliance.

### 8. Clamp it on

Using a **line splitter**, as above. Clip the clamp around the exposed live conductor and make sure
it clicks fully shut.

### 9. Create your app

See [API setup](#api-setup): an app called `pi-energy-clamp` with a collection endpoint called
`usage`.

### 10. Run it

```bash
python energy_clamp.py
```

```
Measuring the bias midpoint...
Bias midpoint: 1.6483 V

Energy clamp running
Assuming 230.0 V mains at 50 Hz

  1.82 A   ~ 418.6 VA   (session 0.007 kWh)
```

Switch the appliance on and off and watch it respond.

## Configuration

| Setting | Default | What it does |
|---|---|---|
| `CLAMP_MAX_AMPS` / `CLAMP_MAX_VOLTS` | `30` / `1.0` | Your clamp's rating |
| `MAINS_VOLTAGE` | `230.0` | Assumed supply voltage |
| `MAINS_HZ` | `50` | Supply frequency |
| `CYCLES_TO_SAMPLE` | `20` | Mains cycles measured per reading |
| `NOISE_FLOOR_AMPS` | `0.08` | Below this counts as zero |

## How the code works

1. **Measure the bias midpoint** at startup.
2. **Sample fast** for 20 mains cycles.
3. **Subtract the bias**, square each sample, average, take the square root — that's RMS.
4. **Scale to amps** using the clamp's rating.
5. **Multiply by assumed voltage** for apparent power, and accumulate energy.

### Why RMS, and not an average

Alternating current spends half its time positive and half negative. Its plain average is **exactly
zero** — which is true and completely useless.

**RMS** (Root Mean Square) works backwards from the name:

1. **Square** every sample — negatives become positive, so nothing cancels
2. **Mean** — average the squares
3. **Root** — square root, undoing the squaring

The result is the equivalent *steady DC* value: the amount of direct current that would heat a
resistor by the same amount. That's why AC is always quoted as RMS, and why "230 V mains" actually
peaks at about 325 V.

### ⚠️ This measures apparent power, not real power

The script reports **VA** (volt-amps), not watts, and that's an honest distinction rather than
pedantry.

Real power in watts requires three things:

| | Have it? |
|---|---|
| Current | ✅ measured by the clamp |
| Voltage | ❌ **assumed** — measuring it safely needs an isolating transformer |
| Phase between them | ❌ not measured |

That third one is **power factor**. Motors, transformers and some power supplies draw current
slightly out of step with the voltage, so they pull more current than their real power consumption
implies.

- A **heater or kettle** has a power factor near 1 — VA ≈ watts, and this kit is accurate.
- A **fridge or washing machine motor** might be 0.6–0.8 — the real figure could be 20–40% lower.

So treat readings as a good relative guide — "the dryer uses about four times the fridge" — rather
than a billing-grade measurement. Your energy supplier's meter measures real power properly.

### Why the noise floor

A clamp on a cable carrying nothing still picks up a little electrical noise, which RMS faithfully
turns into a small positive number. Without a floor, an empty house would appear to draw a few watts
forever, and your session total would climb overnight.

Same principle as the absolute floor in
[pi-earthquake-detector](https://github.com/meowmeowscratch/pi-earthquake-detector).

## Troubleshooting

| What you see | What it means | How to fix it |
|---|---|---|
| Always reads zero | Clamped around a two-core flex | Fields cancel — use a line splitter |
| Reads current with nothing connected | Bias circuit wrong | Check both resistors and the capacitor |
| Empty `i2cdetect` grid | Pi can't see the ADC | Check all four ADS1115 wires |
| Readings jump around | Too few cycles sampled | Increase `CYCLES_TO_SAMPLE` |
| Reading is roughly half expected | Clamp not fully closed | Click it properly shut |
| Consistently ~20–40% high on motors | Power factor | Expected — see above |
| Values scale wrongly | Clamp rating wrong | Check `CLAMP_MAX_AMPS` against the label |
| Slow drift over hours | Temperature affecting the bias | The startup measurement handles most of it; restart to re-measure |

## API setup

1. **Sign up** at [meowmeowscratch.com](https://meowmeowscratch.com) and log in.
2. **Create an app** named exactly `pi-energy-clamp`.
3. **Add a collection endpoint** named exactly `usage`.
4. **Add these fields:**

   | Field name | Type | What it holds |
   |---|---|---|
   | `amps` | number | RMS current |
   | `apparent_power_va` | number | Volt-amps |
   | `session_watt_hours` | number | Energy since start |
   | `session_cost` | number | Estimated cost |
   | `assumed_voltage` | number | The voltage assumed |
   | `recorded_at` | text | When measured |

## Where to next

- **[pi-power-monitor](https://github.com/meowmeowscratch/pi-power-monitor)** — measures real power
  properly, on low-voltage DC where it's safe to do so.
- **[pi-noise-monitor](https://github.com/meowmeowscratch/pi-noise-monitor)** — the same ADS1115 and
  the same fast-sampling approach on a different waveform.
- **[pi-vibration-logger](https://github.com/meowmeowscratch/pi-vibration-logger)** — tell when the
  washing machine finishes without measuring its electricity at all.
- [meow meow scratch docs](https://meowmeowscratch.com/docs)
- [meow-sdk on GitHub](https://github.com/meowmeowscratch/meow-sdk)

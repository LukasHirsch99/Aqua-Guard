# Aquaguard — MicroPython Prototype Emulator

ESP8266/ESP32/RP2040 board driving NeoPixel LED + piezo buzzer + button.
Wizard-of-Oz simulation of a water guard system.

## Hardware

| Component | GPIO | Notes |
|-----------|------|-------|
| NeoPixel  | 2    | WS2812 strip, 4 LEDs default |
| Buzzer    | 4    | PWM passive piezo |
| Button    | 14   | PULL_UP, GND = pressed |

Change pin assignments at top of `main.py`.

## Modes

| Mode | LED | Buzzer |
|------|-----|--------|
| safe | green | off |
| warning | orange | 2kHz pulse (800ms on / 400ms off) |
| danger | red | 4kHz pulse (100ms on / 100ms off) |
| acknowledge | — | silences buzzer (warning/danger only), LED unchanged |

## Usage

### 1. Flash to board

Copy `main.py` to board root via Thonny, ampy, or `mip`.

This command copies `main.py` and restarts the board.
```bash
mpremote fs cp main.py : && mpremote reset
```

On boot board starts WiFi AP `Aquaguard` (password `12345678`) + HTTP server on
port 80.

### 2. Web UI

Connect to `Aquaguard` WiFi, open `http://192.168.4.1`.
Three buttons: SAFE / WARNING / DANGER. Shows current state.

### 3. Host CLI (recommended)

```bash
pip install pyserial
```

**One-shot commands:**

```bash
python aquacli.py warning
python aquacli.py w              # shorthand
python aquacli.py -p /dev/ttyUSB0 danger
python aquacli.py a              # acknowledge (silence buzzer)
```

**Interactive mode:**

```bash
python aquacli.py -i
```

Auto-detects serial port. Override with `-p /dev/ttyUSB0`.

Shorthands: `s` (safe), `w` (warning), `d` (danger), `a` (acknowledge).

### 4. Serial terminal (manual)

```bash
picocom /dev/ttyUSB0 -b 115200
# or screen /dev/ttyUSB0 115200
```

On boards with `_thread` (ESP32): REPL prompt appears, type `safe()`,
`warning()`, `danger()`, `disarm()`.

On ESP8266 (no `_thread`): type bare words + Enter: `safe`, `warning`,
`danger`, `acknowledge`.

**Note:** Manual typing strains ESP8266 WiFi. Use `aquacli.py` for reliable operation.

### 5. REPL (for development)

Press Ctrl+C to halt `main.py`, then:

```python
from main import *
warning()
safe()
```

## Files

- `main.py` — firmware, runs on device
- `aquacli.py` — host-side CLI tool (Python 3 + pyserial)

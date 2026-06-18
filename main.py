"""
main.py — MicroPython Aquaguard Prototype Emulator

Hardware target: ESP32 / Raspberry Pi Pico W
Peripherals:     NeoPixel LED strip, piezo buzzer, momentary button
Network:         WiFi AP + HTTP server (Wizard of Oz web UI)

Modes:
  safe    — LED green,  buzzer off
  warning — LED orange, buzzer slow deep beep 2kHz (800ms on, 400ms off)
  danger  — LED red,    buzzer rapid annoying pulse 4kHz (100ms on, 100ms off)
  disarm  — hold button 2s in warning/danger → silence buzzer, keep LED
  reset   — UI safe command returns LED to green + buzzer off
"""

from machine import Pin, PWM
from neopixel import NeoPixel
import utime
import sys
import network
import socket

# ─── Pin Config ───────────────────────────────────────────────────
PIN_NEOPIXEL = 2  # data pin for WS2812 strip
NUM_LEDS = 4  # change to match your strip length
PIN_BUZZER = 4  # PWM
PIN_BUTTON = 14  # PULL_UP, GND=press

# ─── WiFi AP Config ───────────────────────────────────────────────
AP_SSID = "Aquaguard"
AP_PASS = "12345678"
AP_PORT = 80

# ─── Constants ────────────────────────────────────────────────────
BUTTON_DEBOUNCE_MS = 50
BUTTON_HOLD_MS = 1500  # 1.5 seconds
BUZZER_WARN_FREQ = 2000  # Hz
BUZZER_DANGER_FREQ = 4000  # Hz

# ─── Globals ──────────────────────────────────────────────────────
current_mode = "safe"
silenced = False  # button silenced buzzer; LED unchanged

last_btn = 1
btn_press_start = 0

buz_toggle = 0
buz_state = False

# ─── Init Hardware ────────────────────────────────────────────────
np = NeoPixel(Pin(PIN_NEOPIXEL), NUM_LEDS)

buz = PWM(Pin(PIN_BUZZER))
buz.duty_u16(0)

btn = Pin(PIN_BUTTON, Pin.IN, Pin.PULL_UP)


# ─── LED ──────────────────────────────────────────────────────────
def set_color(r, g, b):
    for i in range(NUM_LEDS):
        np[i] = (r, g, b)
    np.write()


def color_safe():
    set_color(0, 255, 0)  # green


def color_warning():
    set_color(255, 100, 0)  # orange


def color_danger():
    set_color(255, 0, 0)  # red


def color_off():
    set_color(0, 0, 0)


# ─── Buzzer ───────────────────────────────────────────────────────
def buz_on(freq=2000):
    buz.freq(freq)
    buz.duty_u16(32768)


def buz_off():
    buz.duty_u16(0)


# ─── State Machine ────────────────────────────────────────────────
def enter_safe():
    global current_mode, silenced
    current_mode = "safe"
    silenced = False
    color_safe()
    buz_off()
    print("STATE:safe")


def enter_warning():
    global current_mode, silenced
    current_mode = "warning"
    silenced = False
    color_warning()
    print("STATE:warning")


def enter_danger():
    global current_mode, silenced
    current_mode = "danger"
    silenced = False
    color_danger()
    print("STATE:danger")


# ─── WiFi AP ──────────────────────────────────────────────────────
def start_ap():
    ap = network.WLAN(network.AP_IF)
    ap.config(essid=AP_SSID, password=AP_PASS, authmode=network.AUTH_WPA_WPA2_PSK)
    ap.active(True)

    print(f"AP starting: {AP_SSID}")
    timeout = 10
    while not ap.active() and timeout:
        utime.sleep(1)
        timeout -= 1

    if ap.active():
        print(f"AP active @ {ap.ifconfig()[0]}")
    else:
        print("AP failed to start")

    return ap


# ─── Web Server ───────────────────────────────────────────────────
HTML_TMPL = """\
HTTP/1.0 200 OK\r
Content-Type: text/html\r
Connection: close\r
\r
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Aquaguard Control</title>
<style>
  body{font-family:sans-serif;text-align:center;padding:2rem;background:#1a1a1a;color:#fff}
  h1{font-size:2rem;margin-bottom:2rem}
  .btn{display:block;width:280px;margin:1rem auto;padding:1.5rem;font-size:1.5rem;
       border:none;border-radius:12px;cursor:pointer;color:#fff;font-weight:bold}
  .btn:active{opacity:.7}
  .safe{background:#28a745}
  .warning{background:#e67e00}
  .danger{background:#dc3545}
  .status{margin-top:2rem;font-size:1.2rem;color:#aaa}
</style>
</head>
<body>
<h1>&#x1f6f0; Aquaguard</h1>
<form action="/safe" method="post"><button class="btn safe">&#x1f7e2; SAFE</button></form>
<form action="/warning" method="post"><button class="btn warning">&#x1f7e0; WARNING</button></form>
<form action="/danger" method="post"><button class="btn danger">&#x1f534; DANGER</button></form>
<div class="status">Current: %s</div>
</body>
</html>"""


def start_server():
    addr = socket.getaddrinfo("0.0.0.0", AP_PORT)[0][-1]
    s = socket.socket()
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(addr)
    s.listen(2)
    s.setblocking(False)
    print(f"HTTP server on port {AP_PORT}")
    return s


def handle_web(srv):
    try:
        cl, _ = srv.accept()
        cl.setblocking(True)
        cl.settimeout(2)
    except OSError:
        return  # no connection

    try:
        req = cl.recv(1024).decode("utf-8")
        if not req:
            cl.close()
            return

        method = req.split(" ")[0]
        path = req.split(" ")[1] if len(req.split(" ")) > 1 else "/"

        if method == "POST":
            if path == "/safe":
                enter_safe()
            elif path == "/warning":
                enter_warning()
            elif path == "/danger":
                enter_danger()
            resp = HTML_TMPL % current_mode
        elif method == "GET" and path == "/status":
            resp = "HTTP/1.0 200 OK\r\nContent-Type: text/plain\r\n\r\n" + current_mode
        else:
            resp = HTML_TMPL % current_mode

        cl.sendall(resp.encode("utf-8"))
    except Exception as e:
        print(f"HTTP err: {e}")
    finally:
        cl.close()


# ─── Serial Command Handler (Wizard of Oz) ───────────────────────
def handle_serial():
    global silenced
    try:
        import select

        ready = select.select([sys.stdin], [], [], 0)[0]
    except ImportError:
        return
    if not ready:
        return
    raw = sys.stdin.readline()
    cmd = raw.strip().lower()
    if cmd in ["safe", "s", "green"]:
        enter_safe()
    elif cmd in ["warning", "w", "orange"]:
        enter_warning()
    elif cmd in ["danger", "d", "red"]:
        enter_danger()
    elif cmd == "acknowledge" and current_mode in ("warning", "danger"):
        silenced = True
        buz_off()


# ─── Button ───────────────────────────────────────────────────────
def handle_button():
    global last_btn, btn_press_start, silenced

    now = btn.value()

    if now != last_btn:
        utime.sleep_ms(BUTTON_DEBOUNCE_MS)
        now = btn.value()

    if now == 0 and last_btn == 1:  # press start
        btn_press_start = utime.ticks_ms()

    if now == 0 and current_mode in ("warning", "danger") and not silenced:
        held = utime.ticks_diff(utime.ticks_ms(), btn_press_start)
        if held >= BUTTON_HOLD_MS:
            silenced = True
            buz_off()
            print("BTN:silenced")

    last_btn = now


# ─── Buzzer Pattern (non-blocking) ───────────────────────────────
def tick_buzzer():
    global buz_toggle, buz_state

    if current_mode == "safe" or silenced:
        buz_off()
        buz_state = False
        return

    if current_mode == "warning":
        on_ms = 800
        off_ms = 400
        freq = BUZZER_WARN_FREQ
    elif current_mode == "danger":
        on_ms = 100
        off_ms = 100
        freq = BUZZER_DANGER_FREQ
    else:
        buz_off()
        return

    interval = off_ms if buz_state else on_ms
    now = utime.ticks_ms()
    if utime.ticks_diff(now, buz_toggle) >= interval:
        buz_state = not buz_state
        if buz_state:
            buz_on(freq)
        else:
            buz_off()
        buz_toggle = now


# ─── Background Loop ─────────────────────────────────────────────
def run_loop(srv, use_serial=False):
    while True:
        if use_serial:
            handle_serial()
        handle_button()
        tick_buzzer()
        handle_web(srv)
        utime.sleep_ms(20)


# ─── CLI / REPL Commands ─────────────────────────────────────────
def safe():
    enter_safe()


def warning():
    enter_warning()


def danger():
    enter_danger()


def disarm():
    global silenced
    if current_mode in ("warning", "danger"):
        silenced = True
        buz_off()
        print("CMD:silenced")
    else:
        print("disarm only valid in warning/danger mode")


def help():
    print("Commands: safe()  warning()  danger()  disarm()  help()")


# ─── Main ─────────────────────────────────────────────────────────
if __name__ == "__main__":
    start_ap()
    srv = start_server()
    enter_safe()

    try:
        import _thread

        _thread.start_new_thread(run_loop, (srv,))
        print("REPL CLI active — type safe(), warning(), danger(), disarm()")
    except ImportError:
        print("No _thread — type commands: safe warning danger disarm (or s w d)")
        run_loop(srv, use_serial=True)

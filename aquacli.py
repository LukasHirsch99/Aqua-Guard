"""
aquacli.py — Host-side CLI for Aquaguard device via serial.

Usage:
  python aquacli.py warning              # one-shot command
  python aquacli.py -i                   # interactive mode
  python aquacli.py -p /dev/ttyUSB0 s    # specify port, short alias
"""

import sys
import time
import argparse

try:
    import serial
    import serial.tools.list_ports
except ImportError:
    print("pyserial required: pip install pyserial")
    sys.exit(1)


def find_port():
    ports = serial.tools.list_ports.comports()
    for p in sorted(ports):
        if p.vid is not None or "USB" in p.description or "UART" in p.description:
            return p.device
    if ports:
        return ports[0].device
    return None


def open_serial(port=None, baud=115200):
    if port is None:
        port = find_port()
        if port is None:
            print("No serial port found. Specify with --port.")
            sys.exit(1)
        print(f"Auto-detected: {port}")

    try:
        conn = serial.Serial(port, baud, timeout=2, write_timeout=1)
    except serial.SerialException as e:
        print(f"Failed to open {port}: {e}")
        sys.exit(1)

    # flush stale data
    time.sleep(0.5)
    conn.reset_input_buffer()
    conn.reset_output_buffer()
    return conn


SHORT_ALIASES = {
    "s": "safe",
    "w": "warning",
    "d": "danger",
    "a": "acknowledge",
}

VALID_CMDS = ["safe", "warning", "danger", "acknowledge"]


def resolve_cmd(raw):
    raw = raw.strip().lower()
    raw = SHORT_ALIASES.get(raw, raw)
    return raw if raw in VALID_CMDS else None


def send_command(conn, cmd):
    conn.write((cmd + "\n").encode("utf-8"))
    conn.flush()
    # read response lines
    t0 = time.time()
    lines = []
    while time.time() - t0 < 1.5:
        if conn.in_waiting:
            line = conn.readline().decode("utf-8", errors="replace").strip()
            lines.append(line)
            if (
                line.startswith("STATE:")
                or line.startswith("BTN:")
                or line.startswith("CMD:")
            ):
                return lines
        time.sleep(0.01)
    return lines


def interactive(conn):
    print(
        "Aquaguard CLI — type commands (safe/warning/danger/disarm). Ctrl+C or empty line to quit."
    )
    print("Shorthands: s(afe) w(warning) d(danger) a(cknowledge)")
    while True:
        try:
            raw = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not raw:
            break
        cmd = resolve_cmd(raw)
        if cmd is None:
            print(f"Unknown: {raw}. Valid: safe warning danger disarm")
            continue
        resp = send_command(conn, cmd)
        for line in resp:
            print(f"  {line}")


def main():
    ap = argparse.ArgumentParser(description="Aquaguard serial CLI")
    ap.add_argument("-p", "--port", help="Serial port (e.g. /dev/ttyUSB0)")
    ap.add_argument("-b", "--baud", type=int, default=115200)
    ap.add_argument("-i", "--interactive", action="store_true", help="Interactive mode")
    ap.add_argument(
        "command", nargs="?", help="Command: safe/warning/danger/acknowledge (or s/w/d/a)"
    )
    args = ap.parse_args()

    cmd = resolve_cmd(args.command) if args.command else None
    if not args.interactive and cmd is None:
        ap.print_help()
        sys.exit(1)

    conn = open_serial(args.port, args.baud)

    print(f"Port: {conn.port} @ {conn.baudrate}")

    if args.interactive:
        interactive(conn)
    else:
        resp = send_command(conn, cmd)
        for line in resp:
            print(line)

    conn.close()


if __name__ == "__main__":
    main()

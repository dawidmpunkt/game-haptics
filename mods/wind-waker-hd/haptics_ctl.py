"""haptics_ctl.py 0.6 | + | - | mix on|off | slots N [--port 47800]: control the running bridge.
  0.6 / + / -     haptics intensity (0..1; +/- = 0.1 steps)
  mix on|off      focus mixer (at most N effects felt, priorities, whitespace, hit gate)
  slots N         focus mixer: effects felt at once (1..4)
Stand-in for the VR menu: same UDP control message {"cmd": "haptics", ...} on the bridge's event port.
Own code, 2026-11-19 / 2026-11-20."""
import argparse, json, socket


def message(value, arg=None):
    msg = {"cmd": "haptics"}
    if value == "mix":
        if arg not in ("on", "off"):
            raise SystemExit("mix on|off")
        msg["mix"] = arg == "on"
    elif value == "slots":
        msg["slots"] = int(arg)
    elif value in ("+", "-"):
        msg["step"] = 0.1 if value == "+" else -0.1
    else:
        msg["intensity"] = float(value)
    return msg


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("value", help="0..1, + / -, mix, slots")
    ap.add_argument("arg", nargs="?", help="on|off for mix, N for slots")
    ap.add_argument("--port", type=int, default=47800)
    a = ap.parse_args(argv)
    msg = message(a.value, a.arg)
    socket.socket(socket.AF_INET, socket.SOCK_DGRAM).sendto(json.dumps(msg).encode(), ("127.0.0.1", a.port))
    print(f"sent {msg}")


if __name__ == "__main__":
    main()

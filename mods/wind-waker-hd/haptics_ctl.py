"""haptics_ctl.py 0.6 | + | - [--port 47800]: set the bridge's haptics intensity (0..1; +/- = 0.1 steps).
Stand-in for the VR menu slider: same UDP control message {"cmd": "haptics", ...} on the bridge's event port.
Own code, 2026-11-19."""
import argparse, json, socket


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("value", help="0..1, or + / - for a 0.1 step")
    ap.add_argument("--port", type=int, default=47800)
    a = ap.parse_args(argv)
    msg = {"cmd": "haptics"}
    if a.value in ("+", "-"):
        msg["step"] = 0.1 if a.value == "+" else -0.1
    else:
        msg["intensity"] = float(a.value)
    socket.socket(socket.AF_INET, socket.SOCK_DGRAM).sendto(json.dumps(msg).encode(), ("127.0.0.1", a.port))
    print(f"sent {msg}")


if __name__ == "__main__":
    main()

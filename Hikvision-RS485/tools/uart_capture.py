"""Read-only UART activity timing; no raw bytes persisted or printed."""
import argparse
import time

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port", required=True)
    p.add_argument("--seconds", type=float, default=30)
    a = p.parse_args()
    import serial
    with serial.Serial(a.port, 115200, timeout=.1) as s:
        start = time.monotonic()
        print("Passive RX capture ready; raw contents suppressed.")
        while time.monotonic() - start < a.seconds:
            data = s.read(s.in_waiting or 1)
            if data:
                print(f"{time.monotonic()-start:.3f}s: {len(data)} bytes", flush=True)
if __name__ == "__main__":
    main()

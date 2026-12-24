"""Privacy-preserving, operator-driven bench diagnostics."""
import argparse
import time
from .reader import Reader
from .protocol import FrameError

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", required=True)
    parser.add_argument("--address", type=int, default=1, choices=range(1, 16))
    parser.add_argument("--seconds", type=float, default=15)
    parser.add_argument("--interval", type=float, default=0.1)
    parser.add_argument("--clear-events", action="store_true",
                        help="Explicitly consume pending test reports")
    parser.add_argument("--feedback", choices=["04","05","08","09","0c","0d"],
                        help="Send one observed feedback pattern (may beep)")
    args = parser.parse_args()
    if args.seconds <= 0 or args.interval < 0.025:
        parser.error("positive duration and interval >= 0.025 required")
    import serial
    counts = dict(idle=0, reports=0, errors=0)
    try:
        with serial.Serial(args.port, 19200, timeout=0.25, write_timeout=0.5) as port:
            reader = Reader(port, args.address)
            reader.handshake()
            print("Handshake validated; version:", reader.version(), flush=True)
            if args.feedback:
                reader.poll()
                reader.feedback(int(args.feedback, 16))
                print("Feedback acknowledged (observe physical effect)")
            end = time.monotonic() + args.seconds
            while time.monotonic() < end:
                try:
                    event = reader.poll()
                    if event is None:
                        counts["idle"] += 1
                    else:
                        counts["reports"] += 1
                        print("Report:", event.kind, "[REDACTED]", flush=True)
                        if args.clear_events:
                            reader.acknowledge_credential()
                except (FrameError, TimeoutError):
                    counts["errors"] += 1
                    print("Invalid/missing transaction; no action", flush=True)
                time.sleep(args.interval)
    except KeyboardInterrupt:
        print("Stopped")
    except (OSError, FrameError, TimeoutError) as e:
        print("Bench session stopped:", type(e).__name__)
        return 1
    finally:
        print("Counts (reports are not unique presentations):", counts)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())

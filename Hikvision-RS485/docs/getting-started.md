# Getting started

1. Prepare a standalone test reader and adapter (see [hardware](hardware.md)).
2. Install Python and package following the README.
3. Run the CLI at the known speed and address. If silent, first verify COM port, polarity, signal ground and DIP configuration.
4. Confirm firmware identification, then idle polls.
5. Present a dummy card or submit a dummy PIN with #. The CLI reports event type only.
6. Repeat with explicit event acknowledgement if required.

```powershell
python -m hikvision_rs485.cli --port COM4 --address 1 --seconds 30 --clear-events
```

The acknowledgement clears the reader's currently pending event; do not run this on a live system. Without the flag, the report naturally expires and may be counted multiple times.

One quiet feedback test while polling:

```powershell
python -m hikvision_rs485.cli --port COM4 --address 1 --seconds 10 --feedback 04
```

Other feedback values may sound the buzzer. See [feedback](protocol/feedback.md).

For UART activity only, after identifying the correct voltage and pinout:

```powershell
python tools/uart_capture.py --port COM6 --seconds 30
```

This tool reports timing and byte counts only. Physically connect adapter receive and ground only. Do not connect its supply or TX to an unidentified connector.

The CLI is synchronous, bench-only and stops on startup failure. Invalid poll replies are counted, not accepted. No automatic access decision, persistent event store, bus scheduler or production reconnection state machine is implemented.

For multi-reader or OSDP diagnostics, see the README. Start with 50 ms or more between transactions and use the dedicated silent bus-only mode.

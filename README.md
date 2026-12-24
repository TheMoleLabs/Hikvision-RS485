# Hikvision RS485 Reader Protocol

**TheMoleLabs · Build. Test. Refine.**

Independent interoperability research and an experimental Python reference for legacy Hikvision access-control readers.

![Bench architecture](docs/diagrams/architecture.svg)

> **Version 0.1.0 — 24 December 2026**
>
> Four physical readers tested; three firmware versions on one DS-K1108MK. Independent bench interoperability research, not a certified or production-ready access-control system. No lock or gate control is included.

## Why this exists

Older readers can be mechanically excellent yet difficult to integrate without a matching vendor controller. This project records reproducible bench observations, explains the legacy RS485 protocol, and provides a small independent implementation to help owners evaluate compatibility before replacing hardware.

The original test bench progressed from no serial responses to working identification, polling, card and PIN reporting, event acknowledgement and audible/visual feedback.

## What's working?

| Feature | Status |
|---|---|
| Legacy handshake, version, polling, card events, clear | Confirmed on all four readers |
| Legacy PIN, LED and buzzer feedback | Model-dependent; see compatibility and feedback |
| Shared bus and power-cycle recovery | Confirmed in short bench tests |
| Clear OSDP polling | Confirmed on DS-K1108MK (updated), DS-K1107M and DS-K1107AMK |
| OSDP raw card reports, tamper and keypad | Confirmed in scoped tests |
| DESFire discrepancy on older 1108 | Resolved on tested cards by upgrading from V2.1.0 to V2.1.1 |
| Authenticated DESFire, Secure Channel | Not demonstrated |

See the [compatibility matrix](docs/compatibility.md) and [evidence log](docs/evidence.md) for exact scope.

## Quick start

Use an isolated bench reader that you own, with no lock, gate actuator or live access system connected. See [hardware](docs/hardware.md) before wiring.

Requires Python 3.9+ and a supported USB–RS485 adapter.

```sh
python -m venv .venv
```

Activate the virtual environment before installing (Windows PowerShell: ` .\.venv\Scripts\Activate.ps1 `; Linux/macOS: `source .venv/bin/activate`). Alternatively use its Python executable directly. Then run `python -m pip install -e .`.

```powershell
python -m hikvision_rs485.cli --port COM4 --address 1 --seconds 15
```

Linux example: change `COM4` to your serial device, such as `/dev/ttyUSB0`. Credential contents are not displayed. Without `--clear-events`, repeated reports may represent one physical presentation. See [getting started](docs/getting-started.md) for additional diagnostics.

## Documentation

| Topic | Reference |
|---|---|
| Wiring, bench setup | [Hardware](docs/hardware.md) |
| Reader model and firmware support | [Compatibility](docs/compatibility.md) |
| OSDP bench observations | [OSDP](docs/protocol/osdp.md) |
| DESFire identifier investigation | [DESFire regression](docs/protocol/desfire.md) |
| Firmware upgrade evidence | [Upgrade history](docs/diagnostics/firmware-upgrades.md) |
| Byte layout, CRC | [Framing](docs/protocol/framing.md) |
| Initialisation, polling and recovery | [Session](docs/protocol/session.md) |
| RFID/PIN reports and acknowledgement | [Credentials](docs/protocol/credentials.md) |
| LEDs and buzzer | [Feedback](docs/protocol/feedback.md) |
| Tamper and unanswered questions | [Unverified features](docs/protocol/unverified.md) |
| UART, firmware observations | [Diagnostics](docs/diagnostics/uart.md) |
| Test observations | [Evidence ledger](docs/evidence.md) |

## Bench diagnostics

Start with short, silent polling on a disconnected bench; only use dummy credentials. The historical standalone test runner supports full guided tests, but they can be lengthy and audible.

```powershell
python tools/hikvision_reader_test.py --port COM4 --addresses 1,2,3,4 --bus-only --polls 20 --isolated-bench
python tools/hikvision_reader_test.py --self-test
python tools/osdp_probe.py --port COM4 --addresses 1,3,4 --isolated-bench
```

The legacy runner writes a sanitised JSON report beside its script by default; use `--out` for a different path. `--bus-performance` runs a standalone spacing sweep, including a deliberately aggressive 10 ms case that produced losses on the original bench. Each physical bench is different. No operational access controls should be connected.

## Testing

Offline protocol tests use generated fixtures and a simulated serial port. Physical compatibility requires the relevant reader on a bench.

```sh
python -m unittest discover -s tests -v
```

If dependencies cannot be installed, run from the repo root with `PYTHONPATH=src` (PowerShell: `$env:PYTHONPATH = "src"`).

## Scope and security

Observed legacy frames expose credential data and use an error-detection CRC; neither provides proof of authenticity. Do not expose the serial bus or diagnostic output to an untrusted network. Do not use these examples to drive physical access decisions. A production system requires independent security, availability and safety assessment, including credential protection, stale event handling, and secure failure behaviour.

This repository is independent of and not endorsed by Hikvision. It contains no vendor firmware, decompiled source, or real credential captures. See [SECURITY.md](SECURITY.md).

## Contributing and licensing

The original project code and documentation are released under the [MIT licence](LICENSE), copyright TheMoleLabs. See [ROADMAP.md](ROADMAP.md) and [CONTRIBUTING.md](CONTRIBUTING.md). Vendor firmware and decompiled code are not included or licensed by this project.

### Hardware donations welcome

Have a spare **Hikvision** reader, a different firmware revision or a model not yet covered? Hardware donations and reproducible anonymised test results are particularly valuable to our research. Please contact TheMoleLabs before sending equipment. No operational credentials, private configuration or firmware binaries, please.

**Build. Test. Refine.**

# Legacy framing and integrity

Evidence: hardware captures from DS-K1108MK V2.0.3, corroborated by analysis of a later firmware family. All indices are zero-based and bytes hexadecimal.

![Request frame](../diagrams/request-frame.svg)

| Offset | Field |
|---|---|
| 0 | 24 (host start) |
| 1 | Host sequence, modulo 256 |
| 2 | Reader address |
| 3 | 00 observed |
| 4 | Command |
| 5 | Negative payload byte count modulo 256 |
| 6.. | Payload, including its own length byte |
| End − 3 | 03 terminator |
| End − 2.. | CRC low byte, high byte |

Request payload count N gives total frame length N+9. Inner request length equals N in every tested command. The complete handshake frame at sequence 1, address 1 is `24 01 01 00 12 FE 02 00 03 12 27`.

![Response frame](../diagrams/response-frame.svg)

| Offset | Field |
|---|---|
| 0 | 42 (reader start) |
| 1 | Independent reader sequence |
| 2 | Reader address |
| 3 | 00 observed |
| 4 | Request command OR 80 |
| 5 | Echo of host sequence |
| 6 | 00 observed |
| 7 | Negative payload byte count modulo 256 |
| 8.. | Payload |
| End − 3 | 03 |
| End − 2.. | CRC low, high |

Response length = N+11. Unlike requests, response inner length usually excludes its own byte. Do not treat the embedded 03 as a delimiter: it can occur within payloads. Read by length, validate total size, terminator, CRC and request correlation before interpreting the payload. Unsupported structures must remain unknown, not be silently decoded.

Idle example: `42 05 01 00 90 02 00 F8 07 01 05 01 00 00 03 06 03 2E D4` (observed).

## CRC

The observed algorithm is CRC-16/ARC: initial 0000, reflected polynomial A001 (normal polynomial 8005), no final XOR. Check vector ASCII `123456789` → BB3D. Include start through terminator, serialize little-endian. This detects accidental corruption; it is not message authentication.

Host and reader sequence values are independent; repeated, jumped and reset host counters were accepted for the bench polls. The reader sequence rolled from FF to 00. Do not use these counters as anti-replay protection.

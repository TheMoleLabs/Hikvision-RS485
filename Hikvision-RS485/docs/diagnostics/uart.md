# Passive diagnostic UART

**Hardware evidence:** the DS-K1108MK boot output was captured through COM6 at 115,200 baud, 8N1 using a USB–TTL adapter. The following JP3 pinout was confirmed by the bench operator on the tested DS-K1108MK board. Pitch estimate was approximately 1.5 mm across four pins.

| JP3 pin | Reader connection | USB–TTL adapter |
|---|---|---|
| 1 | 3.3 V | Leave disconnected |
| 2 | RX (device receive) | TX (adapter transmit) |
| 3 | TX (device transmit) | RX (adapter receive) |
| 4 | Ground | GND |

The reader was powered externally during testing; JP3 pin 1 was not connected to the adapter. For passive capture, connect only pins 3 and 4. Use a compatible 3.3 V logic-level adapter and common ground. Verify the physical pin numbering and board revision before connecting; this pinout is not confirmed for other reader models. RS485 differential signalling is not interchangeable with TTL UART. Do not supply power from the adapter or connect TX to an unverified pin.

## Boot and firmware observations

| Field | Observed |
|---|---|
| Bootloader | STM32F091_boot_V1.0, build 20150831 |
| Application | DS-K1108MK V2.0.3, build 20180316 |
| App start address | 0x08010000 |
| Reader address | 1 |
| Upload protocol flag | 0 (legacy working configuration) |

Boot announces a short update window before jumping to the application. Updates were subsequently completed successfully; see firmware-upgrades.md. Rollback was not tested. No vendor code is distributed here.

Live UART output included `掉线` (offline/disconnected) about once per second without RS485 polling and `信息超时` (information/message timeout) when a pending input expired in paused-poll tests. The latter is not proof of a separate communication failure. Normal combined polling and acknowledgement produced no additional logged lines in the recorded session.

Output includes GBK-encoded Chinese. Raw captured bytes were originally retained privately, but are not included in this repository. The passive activity tool deliberately reports byte counts rather than text or binary content.

## Later firmware analysis

Separate DS-K1107/1108 V2.1.1 firmware inspection revealed OSDP-related strings, parser branches for multiple frame markers, GPIO-based address logic, and an additional internal command parser. This image initially differed from the working unit, but was subsequently installed and booted successfully. It establishes potential code paths, not which user-facing configuration is active or supported on the older device. Text commands tried directly over legacy RS485 yielded no responses. No internal configuration write is implemented.

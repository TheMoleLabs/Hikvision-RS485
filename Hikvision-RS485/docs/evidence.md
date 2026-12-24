# Evidence ledger

Research recorded 21–22 December 2026 on an isolated owner-operated bench. This ledger summarises the conversation's terminal outputs and physical observations, not independent replication by the repository author. Real credential values and raw vendor data are omitted.

| ID | Observation | Outcome / limits |
|---|---|---|
| E01 | Adapter loop test, five baud rates, both directions | 10/10 successful |
| E02 | Legacy handshake/version at five baud rates | Both replies at 19,200 only; model/build identified |
| E03 | Baseline poll run, no interaction | 1 handshake + 119/119 idle poll replies |
| E04 | Invalid CRC / wrong reader address | No reply in each case, next valid request succeeded |
| E05 | Host sequence repeat, jump to 200, reset to 0 | Accepted; reader counter independent, wrap observed |
| E06 | Card and PIN interaction with clear command | 3 test card presentations and 3 PIN submissions each yielded a report and clear ACK |
| E07 | PIN structure | 1–10 characters, leading zeros preserved; * reported as colon; # submission; longer input truncated in test |
| E08 | Card reports without acknowledgement | First idle after 4.343, 4.578, 4.391, 4.391 seconds from first report; 39–41 repeated reports |
| E09 | PIN alone without acknowledgement | First idle after 4.110 and 4.547 seconds |
| E10 | Card then PIN without acknowledgement | First report remained card; idle after 8.765 and 8.578 seconds, no PIN seen |
| E11 | PIN then card without acknowledgement | First report remained PIN; idle after 5.454 and 6.094 seconds |
| E12 | Pause/recovery | 10 and 30 seconds without polling; valid responses resumed without new handshake |
| E13 | Offline visual indication | Started approximately 20 seconds after stopping polls; about nine flashes over ten seconds visually |
| E14 | Card presented in paused polling | Early presentation not recovered; late presentation recovered on resume; no reliable event age field established |
| E15 | Feedback | 04, 05, 08, 09, 0C, 0D patterns observed; state/time affected behaviour |
| E16 | Passive UART | Boot banner at 115,200; offline messages about once per second; pending report timeout messages |
| E17 | Combined serial/UART test | Valid card report and clear ACK; no extra normal-session UART log |
| E18 | Three paused 10-second windows | UART message timeout during each window; resumed polling yielded 28, 28, 27 valid polls; no credential recovered in reported output |
| E19 | Further no-ACK test | First idle after 4.281, 4.656, 4.094 seconds, card/PIN/card respectively |
| F01 | Analysis of V2.1.1 later firmware | CRC table, protocol parser branches, OSDP strings and LED/buzzer paths; different firmware from bench unit |

Timing is from host polling observations, not a precise measurement of internal timers. The number of reports depends on poll interval and serial timeouts. No raw captured credential or unredacted data are necessary to reproduce these conclusions.

## Evidence labels

- **Hardware confirmed:** observed on the specific reader and firmware above.
- **Firmware-derived:** inferred from separate binary analysis; not runtime verified.
- **Synthetic:** generated fixture to exercise the independent parser, never a physical capture.
- **Unverified:** open hypothesis or feature pending tests.

## Subsequent bench evidence, 22–24 December 2026

| ID | Observation | Result and limits |
|---|---|---|
| E20 | 1108 original automated suite | 23 PASS, 2 OBSERVED; 300/300 idle, 31 ms median host-observed time |
| E21 | 1104 automated suite | 20 PASS, 2 OBSERVED, 3 FAIL for reference LED patterns; all 300 idle valid, separate LED selector later demonstrated |
| E22 | 1104 RFID/PIN without clear | First idle 4.672/4.640 s from first observed report; not a fixed timer |
| E23 | 1104 power cycle | 2 initial online polls after disconnect then 8 timeouts; retry 2 recovered 1.297 s after operator confirmation, not boot time; 100/100 idle afterwards |
| E24 | Two-reader bus | 300 idle each, 0 errors; total 30 s |
| E25 | Shared-bus outage of 1104 | 1108 696 successful transactions, 0 errors, max observed poll gap 172 ms; 1104 recovered after 17 reconnect attempts |
| E26 | Two-reader dummy credential exercise | 5 events/5 ACKs each, 0 errors; RFID and PIN routed separately |
| E27 | Three-reader bus IDs 1,2,4 | 300/300 each without errors in one run; another run at 10 ms requested gap gave 44/300, 300/300, 300/300. Reverse order 10 ms gave 5/50, 45/50, 50/50. At 30 and 50 ms, 50/50 each. Adapter, host and topology dependent. |
| E28 | 1107M ID3 baseline | 10/10 idle; MIFARE event length 10, clear 0105, returned idle |
| E29 | Four-reader bus before upgrade | 20/20 each, 0 errors, 5.81 s; requested 50 ms gap |
| E30 | Legacy tamper test | 1104 button and 1108 magnet plate toggles produced unchanged idle; grey wire measurements not sufficient to specify electrical interface |
| E31 | DESFire original | All four detect; 1108 differs from others for test card, repeat consistent; two further cards mismatch vs 1104; MIFARE matched |
| E32 | 1108 V2.1.0 | successful official-package upgrade, 10/10 legacy idle; OSDP polling, ID, CAP, LSTAT; first tamper run had missing replies, repeat mounted/removed/restored 0/1/0 successful |
| E33 | OSDP discovery | 1,3,4 3/3 ACK each, 2 0/3 at 19200; no general unsupported claim |
| E34 | V2.1.0 OSDP DESFire | three 56-bit reports, 1108 different; two-card cascade/BCC pattern unchanged under DIP5 ON/OFF |
| E35 | 1108 V2.1.1 upgrade | UART programming success, exact version, 5/5 legacy polls |
| E36 | DESFire regression | two cards 7/7 bytes match 1 vs 3; same-card three-way OSDP and four-way proprietary all match; 0105 clear ACKs all |
| E37 | V2.1.1 OSDP regression | 1108 tamper 0/1/0 power 0; all three CAP reports lacked function 9; keypad 1 and 4 seven reports, six dummy digits match, Enter reported |
| E38 | UART decimal logs | two decimal strings match final four OSDP bytes interpreted BE32; actual identifiers excluded |
| F02 | DESFire and configuration analysis | M1 auth, Plus selection, ISO14443-4 exchange, fixed application commands; no demonstrated DESFire authentication/protected file access. Unverified internal candidates 77,82,83; excluded from driver. |

Physical inspection: operator considers K1104 robust; K1107 resin coverage varied between two specimens. This is a subjective observation, not an ingress or impact test. Original firmware and raw credential logs are not distributed.

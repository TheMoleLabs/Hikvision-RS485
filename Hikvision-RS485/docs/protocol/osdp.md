# OSDP (clear channel bench observations)

This is a small interoperability supplement, not an OSDP specification. Standard OSDP and Hikvision proprietary RS485 are different protocols. At 19200 8N1, three readers accepted both when separately interrogated. The vendor's V2.1.0 release note describes automatic protocol selection. Do not mix protocols or run simultaneous controllers in a deployed system based on this observation.

Frame: optional FF mark (excluded from CRC), 53 start, address (reply sets bit 7), two-byte little-endian frame size (excluding mark), control, command/reply, data, CRC two bytes little-endian. Tested CRC is Python `binascii.crc_hqx(frame_without_crc, 0x1d0f)`. Control bit 2 selects CRC, low two bits are sequence: 0 then 1,2,3,1… in observed tests. Secure-block messages, other checksum modes and multipart messages are outside this diagnostic tool.

| Command | Reply | Observation |
|---|---|---|
| 60 POLL | 40 ACK | 3/3 on addresses 1,3,4; 0/3 on address 2 |
| 61 ID, data 00 | 45 | 1108 V2.1.0 returned identity and firmware 2.1.0; serial omitted |
| 62 CAP, data 00 | 46 | identical triples from 1,3,4: (1,4,1),(3,3,3),(4,4,3),(5,2,2),(8,1,1),(10,128,0) |
| 64 LSTAT | 48 | two bytes, tamper/power; mounted 00 00, removed 01 00, restored 00 00 (1108 both upgraded versions) |
| 60 POLL | 50 RAW | reader number, format, bit count LE16, data. Format 0, 32 bits MIFARE, 56 bits DESFire. |
| 60 POLL | 53 KEYPAD | reader number, count, bytes; seven reports for six dummy digits and Enter on 1 and 4 |

Observed non-credential poll/ACK: TX 53 01 08 00 04 60 BA 00, RX 53 81 08 00 04 40 08 06 (mark not shown).
Capability function 9 (communication security) was not advertised by the three responding units. Secure Channel was not tested through a completed authenticated session. No lock control, key loading or cryptographic authentication is included.

Run `python tools/osdp_probe.py --port COM4 --addresses 1,3,4 --isolated-bench` to discover clear-channel responses; optional `--compare-cards` performs a guided same-card comparison and prints only lengths and equality. This independently written tool has offline tests but the packaged version has not been retested on a physical bus. Do not run concurrently with legacy polling.

Reference: [LibOSDP command and reply codes](https://doc.osdp.dev/protocol/commands-and-replies), [packet structure](https://doc.osdp.dev/protocol/packet-structure), [PD capabilities](https://doc.osdp.dev/protocol/pd-capabilities).

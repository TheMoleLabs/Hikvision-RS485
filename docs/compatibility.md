# Compatibility matrix

**H** = hardware-confirmed for the particular test; **F** = firmware-derived; **U** = unverified; **N/A** = physically absent. No production certification or inference about untested revisions.

| Reader (bench address) | Firmware | Legacy handshake/poll | Legacy card | Legacy PIN | OSDP poll | OSDP DESFire | OSDP keypad |
|---|---|---|---|---|---|---|---|
| DS-K1108MK (1) | V2.0.3 / 20180316 | H | H | H | No reply in initial attempts | U | U |
| DS-K1108MK (1) | V2.1.0 / 20191125 | H | H | U post-upgrade | H | H, incorrect cascade data | U |
| DS-K1108MK (1) | V2.1.1 / 20201118 | H | H | U post-upgrade | H | H, matching 56-bit reports | H, 6 digits + Enter |
| DS-K1104M/MK (2, physical keypad) | V2.0.4 / 20201123 | H | H | H | 0/3 ACKs at 19200; not detected | U | U |
| DS-K1107M (3) | 20201118 | H | H | N/A | H | H | N/A |
| DS-K1107AMK (4) | 20220705 | H | H | H (operator tests; scope not exhaustive) | H | H | H, 6 digits + Enter |

The DS-K1108MK entries refer to one physical unit upgraded in sequence, not three specimens. OSDP status and credential tests were performed in clear mode. Capability function 9 was not advertised by readers 1, 3, 4. Authenticated DESFire and Secure Channel were not demonstrated. Legacy tamper transitions were not observed on 1108/1104; OSDP local status tamper transitions verified on 1108 V2.1.0 and V2.1.1. See [feedback](protocol/feedback.md) for model differences.

Card identifier consistency was tested across all four readers using the legacy protocol after upgrading reader 1; matching raw reports were verified across all three responding OSDP readers. Cross-protocol equivalence and uniqueness are not established.

## Reporting an additional reader (community contributions)

This section is guidance for future contributors; the compatibility results above are complete for the recorded bench tests. If you have tested another reader or firmware revision, use the repository’s compatibility issue template to report the model, hardware revision if known, exact firmware build, DIP configuration, baud rate, test cases and results. Do not cross-flash models or attach firmware, real identifiers, PINs or unredacted logs.

# DESFire EV3 observations: discrepancy and resolution

All four physical readers detected unused DESFire EV3 cards through the legacy protocol. On DS-K1108MK V2.0.3 (20180316), the same card returned a different decimal identifier than readers 2–4; three DESFire cards tested, standard MIFARE control matched on 1 and 2. V2.1.0 build20191125 introduced working OSDP on this hardware but the discrepancy persisted. Three OSDP responders returned 56-bit raw reports; 1108 differed from 1107/1107A.
Two unused cards were examined in detail with OSDP on readers 1 and 3. Reversing byte order or bits did not resolve the mismatch. On 1108, reversing its report into apparent RF order produced the first seven bytes of the two-level cascade sequence:

![Cascade extraction comparison](../diagrams/desfire-cascade.svg)

For each card, the additional byte exactly equalled XOR(0x88, UID0, UID1, UID2), and the five retained UID bytes matched the comparison reader. Two trailing UID bytes were absent. Both DIP 5 positions returned identical affected data for each of the two cards. This is strong evidence of incorrect cascade metadata extraction; the exact code change and independent phone/card UID verification were not performed. The published diagram uses symbolic UID bytes only. A truncated UID may collide with a different card; no collision was demonstrated.

## After V2.1.1 build20201118 on the same 1108

- Legacy handshake, version and five idle polls passed.
- Two cards separately matched all seven raw bytes on readers 1 and 3.
- One same-card comparison across 1,3,4: all matching OSDP raw 56-bit reports.
- One same-card comparison across 1,2,3,4: all six pairwise comparisons matched in proprietary ten-character reports; four clear ACKs 0105.
- 1108 OSDP tamper status still tracked mount, removal and restore.
- 1108 and 1107A OSDP six-digit PIN + Enter matched using seven key reports.
- TTL decimal diagnostic output matched an unsigned big-endian conversion of the final four OSDP data bytes for two cards. This supports a 32-bit representation; direct cross-protocol conversion was not independently verified. Matching within each protocol is not proof of uniqueness or cross-protocol equivalence.

## Limits and security

No user-configurable AES authentication, protected DESFire file read or key provisioning was demonstrated. Firmware contains MIFARE Classic authentication, MIFARE Plus-related application selection and ISO 14443-4 exchange paths; those do not prove authenticated DESFire. Debug traces of the test cards reported identifiers but no explicit DESFire authentication. Clear OSDP also does not secure the link. Do not rely on UID-only reporting as proof a credential is genuine.

Reference: [NXP AN10927 MIFARE product and handling of UIDs](https://www.nxp.com.cn/docs/en/application-note/AN10927.pdf), cascade tag and block check character.

# Credential reports

![Credential lifecycle](../diagrams/credentials.svg)

Observed poll response command 90. For the tested address 1, indices relative to the response **payload** (wire offset 8):

| Index | Observed meaning |
|---|---|
| 0 | L + 14 |
| 1 | 01 |
| 2 | L + 12 |
| 3 | Reader address |
| 4 | 00 |
| 5 | 05, credential-like category |
| 6 | 01 RFID; 02 PIN |
| 7 | L, ASCII credential byte count |
| 8..8+L−1 | ASCII data; preserve leading zeros |
| following 7 bytes | Observed 00 01 01 07 00 00 00; semantics unknown |

Total payload length = L+15. This describes the captured layout only, not a complete specification. The Python parser rejects unexpected shapes. The trailer remains opaque.

RFID reports contained a ten-character decimal string. This is not proof of any particular on-card encoding or secure card authentication. PIN reports were 1–10 characters; # submitted, * appeared as a colon, leading zeros were preserved, and a longer attempt returned ten characters. Individual keypress reporting has not been established.

## Pending event and acknowledgement

A report repeats across polls until it expires or is cleared. The observed clear operation returns an ACK with 01 05; tests with acknowledgement yielded one consumed report per observed presentation. Without it the event commonly persisted around 4–5 seconds. Mixed card/PIN tests retained the first report for longer, and the second was not observed in that run. A single pending slot is a working hypothesis, not a proven buffer implementation.

An application should consume and validate events before acknowledging, and handle a lost acknowledgement or duplicate report. Do not deduplicate by credential value indefinitely: repeated physical presentations can legitimately use the same card. No reliable event ID or timestamp is established.

The reference CLI discards credential values and prints only type. It clears reports only if requested. It does not authenticate users or store credentials.

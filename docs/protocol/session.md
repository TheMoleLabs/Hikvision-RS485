# Session and polling

![Session flow](../diagrams/session.svg)

The reader answered at 19,200 8N1 using these observed transactions (payload bytes include request length).

| Operation | Cmd | Payload | Reply |
|---|---|---|---|
| Initialise | 12 | 02 00 | 92, capabilities-like data |
| Read version | 00 | 02 EE | 80, version text and opaque metadata |
| Poll | 10 | 02 00 | 90, idle or event |
| Clear pending event | 01 | 03 05 00 | 81, 01 05 |
| Reader feedback | 01 | 06 17 00 00 vv 00 | 81, 01 17 |

The 92 reply contained vendor/model-related printable fields, but their semantics were not independently validated; do not use them to identify hardware. The version reply included `DS-K1108MKbuild20180316`, confirmed by the UART boot banner.

Idle payload observed: `07 01 05 01 00 00 03 06`. Addresses 1–4 return this shape with the fourth byte set to their address; other variants may differ.

## Recovery

![Recovery flow](../diagrams/recovery.svg)

- Polls recovered without a new handshake after both 10- and 30-second pauses.
- A repeated handshake also succeeded.
- A bad-CRC and a wrong-address poll each produced no reply; the next correct poll worked.
- LED offline indication appeared at roughly 20 seconds without traffic (visual timing, not a precise specification).
- Reports can expire during an outage. One late card presentation yielded a report on resume; one earlier presentation did not.
- Power-cycle and multi-drop recovery were tested (see evidence ledger); framing noise and long soak tests remain open.

Use configurable polling cadence and independent timeout tracking for each reader. The bench scripts used different read deadlines and sleep intervals; these are not measured protocol latency requirements. A future controller should mark missing readers unavailable promptly and treat post-outage reports as potentially stale. Do not automatically authorise access from a previously queued report.

Reference implementation: startup handshake, strict validation, single synchronous transactions. It does not implement a production reconnect policy.

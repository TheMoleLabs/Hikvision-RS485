# Features not yet verified

| Topic | Evidence / next test |
|---|---|
| Legacy tamper | No changes observed in idle payload during 1104 button and 1108 magnet transitions. OSDP local status worked on 1108; electrical wire interface needs independent engineering verification. |
| Persistent LED control | Different models exhibit different colour behaviour; sustained commands did not establish a universal solid state. |
| Multi-drop limits | Short shared-bus and reconnect tests passed at tested spacing; maximum cable length, reader count, noise and long-duration behaviour remain open. |
| Secure Channel | Capability 9 absent from three responding OSDP readers; no authenticated session established. |
| Authenticated DESFire | No owner-configurable AES protected application/file read demonstrated. |
| Reader-side card+PIN | No authoritative combined-event behavior; treat them separately. |
| Additional commands | Firmware-derived candidate identifiers 77, 82, 83 in an internal command dispatcher; outer framing, full semantics and persistence not verified. Not implemented or tested. |
| Upgrade rollback | Original package retained privately; downgrade/rollback not tested. |

Do not send unknown configuration writes, key commands or arbitrary firmware. Firmware-derived observations are leads only, not operational instructions.

# Audible and visual feedback

Command 01, request payload `06 17 00 00 vv 00`. Confirmed acknowledgement 81 with payload 01 17. ACK establishes that a command was accepted; it does not prove a specific LED state.

| vv | Bench observation |
|---|---|
| 04 | Silent, flashing green |
| 05 | One beep, flashing green observed |
| 08 | Silent, brief green then red |
| 09 | Two beeps, brief green then red |
| 0C | Silent, flashing red then solid red |
| 0D | Three beeps, red/flashing red |

Results varied with the polling state. During ongoing polling, default idle was solid red; after traffic stopped it eventually flashed red. Repeated updates with 08 sustained a slower green flash in one timed test; alternating 04/08 sustained a faster flash. Neither established persistent solid green. Additional variants 0A, 48 and 4A also failed to establish persistent green. Do not interpret these patterns as authoritative access outcomes until physically tested on each model.

The CLI allows one of the six observed values only. See model-specific additions below for later cancellation and colour observations; exact durations and other commands remain unverified. Keep feedback tests short and mindful of nearby people.

## Model-specific additions (hardware observation)

DS-K1104MK build20201123 uses flashing blue during normal polling and red while offline. The last byte in `06 17 00 00 vv ll` controls its LED independently: 0 normal, 1 briefly red, 2 briefly blue, 3 both briefly lit. Combined silent, one-, two- and three-beep commands were acknowledged and physically observed. Values 05/09/0D gave 1/2/3 normal beeps; 45/49/4D gave faster beeps. Cancellation with subcommand 16 acknowledged and stopped the sequence during bench tests; avoid treating a zero feedback value or an ACK as guaranteed cancellation. The tested bench runner implements one bounded cancellation request; the public reference CLI remains deliberately restricted to the original six patterns.

DS-K1108MK/DS-K1107AMK observed feedback patterns broadly resembled each other, unlike 1104. DS-K1107M (no keypad) was not fully feedback-tested. Avoid applying an unverified profile to it. Do not infer exact duration, persistent state or guaranteed effects from these observations.

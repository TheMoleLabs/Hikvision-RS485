# Hardware and bench arrangement

![Dedicated test bus](diagrams/wiring.svg)

## Confirmed setup

- Four readers (addresses 1–4); see compatibility matrix. Initial DS-K1108MK V2.0.3 subsequently upgraded twice.
- USB–RS485 adapter and separate reader power supply.
- 19,200 baud, 8 data bits, no parity, one stop bit (8N1).
- Direct PC-to-reader half-duplex link; no Hikvision controller.
- USB adapter connected to common signal ground; one reader with termination enabled during initial troubleshooting.

Two USB–RS485 adapters exchanged test bytes successfully at 9,600, 19,200, 38,400, 57,600 and 115,200 baud in both directions. This validated the adapters, not reader compatibility at all five speeds. The successful legacy handshake occurred only at 19,200 in the five-rate reader test.

## Wiring checklist

1. Unpowered, verify the actual reader label/manual and supply polarity.
2. Use the rated supply for the specific reader (12 V DC on the tested model); do not power the reader from the serial adapter.
3. Connect RS485 A/B and an appropriate signal reference. Adapter manufacturers may label polarity differently; use the actual equipment markings.
4. Check address and RS485 selection switches against the model's documentation.
5. Use termination at physical bus ends as required by the bus design, not at every reader.
6. Power on one reader before attempting a multi-device test.

The working address was 1. DIP bits 1–4 appear to supply a four-bit address in the inspected firmware, and RS485 selection/termination are model-dependent. Do not assume every revision shares the same switch positions or wire colours. An address-2 request to the address-1 bench reader produced no response; addresses 2, 3 and 4 subsequently operated correctly with the same idle layout and address byte.

## Multiple readers (bench confirmed)

Assign unique addresses and use a daisy-chain bus with a single host and one outstanding request. Measure turnaround, collision recovery, latency and per-reader availability. Three- and four-reader polling was verified; a requested 10 ms spacing caused frequent losses in one bench configuration while 30 and 50 ms passed short runs. Start at 50 ms, then measure your own equipment. The reference library does not schedule concurrent operations.

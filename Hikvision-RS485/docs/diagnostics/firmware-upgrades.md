# Firmware upgrade history — one physical DS-K1108MK

Owner-operated isolated bench; December 24, 2026. Do not treat this as a universal flashing guide. Verify exact product and hardware revision with vendor documentation, use the original model-matched vendor package, stable supply, confirmed UART pinout and a recovery plan. Do not cross-flash other families. No firmware is included. Rollback not tested.

| Firmware | Serial package | App payload bytes | Outcome |
|---|---|---:|---|
| V2.0.3 build180316 | ACS_DS-K1107-1108_GML_GM_V2.0.3_build180316_Serial.bin | 57448 (file minus 48) | original boot |
| V2.1.0 build191125 | ACS_DS-K1107-1108_ST4_GML_GM_V2.1.0_build191125_Serial.bin | 69056 | bootloader reported programming success; legacy 10/10 polls, OSDP added |
| V2.1.1 build201118 | ACS_DS-K1107-1108_ST4_GML_GM_V2.1.1_build201118_Serial.bin | 69512 | programming success; legacy 5/5 polls, OSDP and DESFire regression passed |

Serial-file SHA-256 (operator-calculated; not proof of provenance):
- V2.0.3: 94b5290bad39b30b3438b357dae2a8501f51998b0292b0b10d63f6680a1b8205
- V2.1.0: e8d01de6dc1679da38ff0a87a21d18700201b0bc7c79e484314fd7c2689f3910
- V2.1.1: 0052227b13029817f810cb456a4840dd3bf0d1dafbb8ac4ab1b95ddcccdf6d8d

Bootloader STM32F091_boot_V1.0 build20150831, app base 0x08010000. The older V2.0.3 archive with .zip extension had RAR signature; extract using an appropriate trusted tool. Serial packages have a 48-byte prefix; upload the original serial package, not an extracted raw application. Tera Term on verified 3.3 V TTL UART at 115200 8N1: operator entered boot menu with u within the advertised five-second window, selected option 1, transferred the serial package via YMODEM, waited for programming success and reboot. Option 2 executes old application before an update begins; it is not a rollback mechanism. Bootloader checksum values agreed (V2.1.0 6628420, V2.1.1 6655839). UART boot banner and independent RS485 version query confirmed both applications.

DIP 5: vendor declaration for V2.1.0 states OFF enables M1 encryption and disables NFC virtual card reading; ON reverses this. A later firmware reversal was announced; the V2.1.1 decompiled switch strings suggest OFF disables M1 encryption and ON enables it, not hardware-verified. Neither setting fixed the V2.1.0 DESFire discrepancy. M1 encryption is not DESFire authentication.

Other firmware families: ST3 package V2.0.4 201123, K1104; M2pro1 V1.0.0 211014 inspected for K1107A, hardware build20220705 differs. No upgrades on readers 2–4. A public newer K1104 firmware was not located; this is not confirmation that none exists.

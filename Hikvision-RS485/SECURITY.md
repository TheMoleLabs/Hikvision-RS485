# Security and privacy

Development-only interoperability research. The observed legacy protocol transports plaintext credential strings and its CRC does not authenticate messages. Clear OSDP was also demonstrated; Secure Channel was not advertised by the tested devices. UID-only reports are not proof of card authenticity. This repository provides no lock or relay control and no credential verification.

Use dedicated bench hardware, dummy credentials and an isolated serial link. Do not store raw frames from operational systems, expose a diagnostic port to an untrusted network, or treat a reader report as sufficient proof of legitimate access. For future deployment, assess the complete system including encrypted/authenticated communications, credential storage, physical tamper protection, failure behaviour and emergency egress separately.

Never include real PINs, RFID identifiers, firmware binaries, decompiled source or private network details in reports. A public vulnerability-reporting contact has not been chosen. Until the maintainer sets one, do not post sensitive findings publicly.

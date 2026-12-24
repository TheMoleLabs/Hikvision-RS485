"""Independent implementation of the observed legacy wire format."""
from dataclasses import dataclass, field
from typing import Optional

IDLE = bytes.fromhex("0701050100000306")

def idle_payload(address: int) -> bytes:
    if not 1 <= address <= 15:
        raise FrameError("invalid reader address")
    return IDLE[:3] + bytes([address]) + IDLE[4:]

class FrameError(ValueError):
    """A malformed or unexpected response; never treat as a credential."""

def crc16(data: bytes) -> int:
    """CRC-16/ARC, reflected polynomial 0xA001, initial value 0."""
    c = 0
    for b in data:
        c ^= b
        for _ in range(8):
            c = (c >> 1) ^ (0xA001 if c & 1 else 0)
    return c

def request(seq: int, address: int, command: int, payload: bytes) -> bytes:
    if not 0 <= seq <= 255 or not 1 <= address <= 15 or not 0 <= command <= 127:
        raise ValueError("invalid sequence, DIP address or command")
    if not 1 <= len(payload) <= 255 or payload[0] != len(payload):
        raise ValueError("request payload must include its own length")
    body = bytes([0x24, seq, address, 0, command, -len(payload) & 255]) + payload + b"\x03"
    return body + crc16(body).to_bytes(2, "little")

@dataclass(frozen=True)
class Response:
    sequence: int
    address: int
    command: int
    echo: int
    payload: bytes = field(repr=False)

def parse_response(frame: bytes, *, address: Optional[int] = None,
                   sequence: Optional[int] = None,
                   command: Optional[int] = None) -> Response:
    if len(frame) < 11 or frame[0] != 0x42:
        raise FrameError("invalid response header")
    size = -frame[7] & 255
    if not size or len(frame) != 11 + size or frame[-3] != 3:
        raise FrameError("invalid response length or terminator")
    if crc16(frame[:-2]) != int.from_bytes(frame[-2:], "little"):
        raise FrameError("CRC mismatch")
    if frame[3] or frame[6] or not frame[4] & 0x80:
        raise FrameError("unexpected reserved byte or direction")
    if address is not None and frame[2] != address:
        raise FrameError("unexpected reader address")
    if sequence is not None and frame[5] != sequence:
        raise FrameError("unexpected echoed sequence")
    if command is not None and frame[4] != (command | 0x80):
        raise FrameError("unexpected response command")
    return Response(frame[1], frame[2], frame[4], frame[5], frame[8:-3])

@dataclass(frozen=True)
class Credential:
    kind: str
    value: str = field(repr=False)

def parse_poll(response: Response) -> Optional[Credential]:
    """Recognise only the known idle and credential shapes; error otherwise."""
    if response.command != 0x90:
        raise FrameError("not a poll reply")
    p = response.payload
    if p == idle_payload(response.address):
        return None
    # Lengths and fields from observed 2.0.3 reports; trailer is opaque.
    if len(p) < 16 or p[1] != 1 or p[3] != response.address or p[4:6] != b"\x00\x05":
        raise FrameError("unrecognised poll payload")
    kind, count = p[6:8]
    if kind not in (1, 2) or not 1 <= count <= 10 or len(p) != count + 15:
        raise FrameError("unrecognised credential type or length")
    if p[0] != count + 14 or p[2] != count + 12:
        raise FrameError("invalid nested length")
    try:
        value = p[8:8 + count].decode("ascii")
    except UnicodeDecodeError as exc:
        raise FrameError("non-ASCII credential") from exc
    allowed = "0123456789" if kind == 1 else "0123456789:"
    if any(ch not in allowed for ch in value):
        raise FrameError("unrecognised credential characters")
    return Credential("rfid" if kind == 1 else "pin", value)

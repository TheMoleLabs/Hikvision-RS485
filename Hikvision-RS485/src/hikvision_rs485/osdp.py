"""Small clear-channel OSDP subset for isolated bench diagnostics only."""
from dataclasses import dataclass, field
import binascii

class OSDPError(ValueError):
    pass

def crc(data):
    return binascii.crc_hqx(data, 0x1d0f).to_bytes(2, "little")

def packet(address, sequence, command, data=b""):
    if not (1 <= address <= 126 and 0 <= sequence <= 3 and 0 <= command <= 255):
        raise OSDPError("invalid field")
    n = 8 + len(data)
    if n > 65535:
        raise OSDPError("packet too long")
    p = bytes([0x53,address])+n.to_bytes(2,"little")+bytes([4|sequence,command])+data
    return p+crc(p)

@dataclass(frozen=True)
class Reply:
    code: int
    data: bytes = field(repr=False)

def parse_reply(frame, address, sequence):
    if len(frame) < 8 or frame[:2] != bytes([0x53,address|0x80]):
        raise OSDPError("wrong address or frame")
    if int.from_bytes(frame[2:4],"little") != len(frame) or frame[4] != 4|sequence:
        raise OSDPError("wrong length, control or sequence")
    if crc(frame[:-2]) != frame[-2:]:
        raise OSDPError("bad CRC")
    return Reply(frame[5],frame[6:-2])

def raw_report(reply):
    if reply.code != 0x50 or len(reply.data)<4:
        raise OSDPError("not a raw report")
    fmt=reply.data[1]
    bits=int.from_bytes(reply.data[2:4],"little")
    data=reply.data[4:]
    if not bits or (bits+7)//8!=len(data):
        raise OSDPError("bad bit count")
    return fmt,bits,data

def capabilities(reply):
    if reply.code!=0x46 or len(reply.data)%3:
        raise OSDPError("not a capability report")
    return [tuple(reply.data[i:i+3]) for i in range(0,len(reply.data),3)]

import unittest
from hikvision_rs485.osdp import packet,crc,parse_reply,raw_report,capabilities,OSDPError
from hikvision_rs485.protocol import idle_payload, parse_poll, Response, FrameError

def fixture(code,data=b"",addr=1,seq=0):
    p=bytes([0x53,addr|0x80])+ (8+len(data)).to_bytes(2,"little")+bytes([4|seq,code])+data
    return p+crc(p)

class OSDPTests(unittest.TestCase):
    def test_known_poll_and_ack(self):
        self.assertEqual(packet(1,0,0x60).hex(),"530108000460ba00")
        self.assertEqual(parse_reply(bytes.fromhex("5381080004400806"),1,0).code,0x40)
    def test_synthetic_raw(self):
        data=b"\x01\x02\x03\x04\x05\x06\x07"
        q=parse_reply(fixture(0x50,b"\x00\x00\x38\x00"+data),1,0)
        self.assertEqual(raw_report(q),(0,56,data))
        self.assertNotIn(repr(data),repr(q))
    def test_correlation_and_crc(self):
        f=fixture(0x40)
        for frame,addr,seq in [(f,2,0),(f,1,1),(f[:-1]+bytes([f[-1]^1]),1,0)]:
            with self.assertRaises(OSDPError): parse_reply(frame,addr,seq)
    def test_bad_bits(self):
        q=parse_reply(fixture(0x50,b"\x00\x00\x38\x00\x01"),1,0)
        with self.assertRaises(OSDPError): raw_report(q)
    def test_capabilities(self):
        self.assertEqual(capabilities(parse_reply(fixture(0x46,b"\x08\x01\x01"),1,0)),[(8,1,1)])
    def test_multiple_idle_addresses(self):
        for a in (1,2,3,4):
            self.assertIsNone(parse_poll(Response(1,a,0x90,1,idle_payload(a))))
        with self.assertRaises(FrameError):
            parse_poll(Response(1,2,0x90,1,idle_payload(1)))

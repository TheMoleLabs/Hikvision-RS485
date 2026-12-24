import unittest
from hikvision_rs485.protocol import (crc16, request, parse_response, parse_poll,
                                     FrameError, IDLE)
from hikvision_rs485.reader import Reader

def reply(payload, cmd=0x10, seq=2, device_seq=5, address=1):
    body = bytes([0x42, device_seq, address, 0, cmd | 0x80, seq, 0, -len(payload)&255]) + payload + b"\x03"
    return body + crc16(body).to_bytes(2, "little")

def event(kind, value):
    data = value.encode("ascii")
    n = len(data)
    return bytes([n+14,1,n+12,1,0,5,kind,n]) + data + bytes.fromhex("00010107000000")

class FrameTests(unittest.TestCase):
    def test_crc_check(self):
        self.assertEqual(crc16(b"123456789"), 0xbb3d)

    def test_observed_requests(self):
        for cmd,seq,payload,expected in [
            (0x12,1,b"\x02\x00","2401010012FE0200031227"),
            (0,2,b"\x02\xee","2402010000FE02EE03A791"),
            (0x10,2,b"\x02\x00","2402010010FE0200032BF2"),
            (1,2,bytes.fromhex("061700000500"),"2402010001FA061700000500033B53"),
        ]:
            with self.subTest(cmd=cmd):
                self.assertEqual(request(seq,1,cmd,payload).hex().upper(),expected)

    def test_observed_idle(self):
        f = bytes.fromhex("42050100900200F80701050100000306032ED4")
        self.assertEqual(parse_response(f,address=1,sequence=2,command=0x10).payload,IDLE)
        self.assertIsNone(parse_poll(parse_response(f)))

    def test_synthetic_credentials(self):
        for kind, value, label in [(1,"0000000042","rfid"),(2,"0246","pin"),(2,"12:34","pin"),(2,"7","pin")]:
            c = parse_poll(parse_response(reply(event(kind,value))))
            self.assertEqual((c.kind,c.value),(label,value))
            self.assertNotIn(value,repr(c))

    def test_crc_failure(self):
        f = bytearray(reply(IDLE)); f[-1] ^= 1
        with self.assertRaises(FrameError):
            parse_response(f)

    def test_wrong_length(self):
        for f in [reply(IDLE)[:-1],reply(IDLE)+b"\0",b""]:
            with self.assertRaises(FrameError):
                parse_response(f)

    def test_correlation(self):
        f=reply(IDLE)
        for kw in [dict(address=2),dict(sequence=3),dict(command=0x12)]:
            with self.assertRaises(FrameError):
                parse_response(f,**kw)

    def test_unknown_payload(self):
        with self.assertRaises(FrameError):
            parse_poll(parse_response(reply(b"\x01\x02")))

    def test_bad_nested_length(self):
        p=bytearray(event(2,"0246")); p[7]=9
        with self.assertRaises(FrameError):
            parse_poll(parse_response(reply(p)))

    def test_unexpected_characters(self):
        with self.assertRaises(FrameError):
            parse_poll(parse_response(reply(event(2,"ABCD"))))

    def test_invalid_request(self):
        for args in [(256,1,16,b"\x02\0"),(1,0,16,b"\x02\0"),(1,1,16,b"\x01\0")]:
            with self.assertRaises(ValueError):
                request(*args)

    def test_terminator(self):
        f=bytearray(reply(IDLE)); f[-3]=4; f[-2:]=crc16(f[:-2]).to_bytes(2,"little")
        with self.assertRaises(FrameError):
            parse_response(f)

class FakeSerial:
    def __init__(self, responses):
        self.responses=iter(responses)
        self.data=b""
        self.writes=[]
    def reset_input_buffer(self): self.data=b""
    def write(self, data):
        self.writes.append(data)
        self.data=next(self.responses,b"")
        return len(data)
    def flush(self): pass
    def read(self,n):
        # Explicitly simulate fragmentation.
        n=min(n,3)
        out,self.data=self.data[:n],self.data[n:]
        return out

class ReaderTests(unittest.TestCase):
    def test_fragmented_session_and_wrap(self):
        port=FakeSerial([reply(IDLE,seq=255),reply(event(2,"0246"),seq=0),
                         reply(b"\x01\x05",cmd=1,seq=1)])
        r=Reader(port); r.sequence=255
        self.assertIsNone(r.poll())
        self.assertEqual(r.poll().value,"0246")
        r.acknowledge_credential()
        self.assertEqual([x[1] for x in port.writes],[255,0,1])
        self.assertEqual(port.writes[-1],request(1,1,1,b"\x03\x05\x00"))

    def test_timeout_and_next_valid(self):
        port=FakeSerial([b"\x42",reply(IDLE,seq=2)])
        r=Reader(port)
        with self.assertRaises(TimeoutError):
            r.poll()
        self.assertIsNone(r.poll())

    def test_version_and_feedback(self):
        p=b"\x28\xee"+b"DS-K1108MKbuild20180316".ljust(32,b"\0")+b"\0"*7
        port=FakeSerial([reply(p,cmd=0,seq=1),reply(b"\x01\x17",cmd=1,seq=2)])
        r=Reader(port)
        self.assertEqual(r.version(),"DS-K1108MKbuild20180316")
        r.feedback(4)
        with self.assertRaises(ValueError):
            r.feedback(255)

    def test_ack_wrong_subcommand(self):
        r=Reader(FakeSerial([reply(b"\x01\x17",cmd=1,seq=1)]))
        with self.assertRaises(FrameError):
            r.acknowledge_credential()

if __name__ == "__main__":
    unittest.main()

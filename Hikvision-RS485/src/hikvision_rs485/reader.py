"""Synchronous, single-request transport for a dedicated bench bus."""
from .protocol import FrameError, request, parse_response, parse_poll

class Reader:
    def __init__(self, serial_port, address=1):
        self.port = serial_port
        self.address = address
        self.sequence = 1

    def _read_exact(self, count):
        result = bytearray()
        while len(result) < count:
            chunk = self.port.read(count - len(result))
            if not chunk:
                raise TimeoutError("incomplete or missing reader response")
            result.extend(chunk)
        return bytes(result)

    def exchange(self, command, payload):
        """One outstanding transaction only. Caller must serialize bus access."""
        seq = self.sequence
        packet = request(seq, self.address, command, payload)
        self.sequence = (seq + 1) & 255
        self.port.reset_input_buffer()
        if self.port.write(packet) != len(packet):
            raise OSError("short serial write")
        self.port.flush()
        header = self._read_exact(8)
        if header[0] != 0x42:
            raise FrameError("unexpected start byte; discard transaction")
        size = -header[7] & 255
        frame = header + self._read_exact(size + 3)
        return parse_response(frame, address=self.address, sequence=seq, command=command)

    def handshake(self):
        return self.exchange(0x12, b"\x02\x00")

    def version(self):
        response = self.exchange(0, b"\x02\xee")
        p = response.payload
        if len(p) < 3 or p[0:2] != b"\x28\xee":
            raise FrameError("unrecognised version response")
        try:
            return p[2:34].split(b"\0", 1)[0].decode("ascii")
        except UnicodeDecodeError as exc:
            raise FrameError("invalid version text") from exc

    def poll(self):
        return parse_poll(self.exchange(0x10, b"\x02\x00"))

    def acknowledge_credential(self):
        """Clear current pending report; call only after local consumption."""
        reply = self.exchange(1, b"\x03\x05\x00")
        if reply.payload != b"\x01\x05":
            raise FrameError("unexpected clear acknowledgement")

    def feedback(self, value):
        """Observed short feedback patterns only; no persistent state control."""
        if value not in (0x04, 0x05, 0x08, 0x09, 0x0c, 0x0d):
            raise ValueError("feedback value not in tested set")
        reply = self.exchange(1, bytes([6, 0x17, 0, 0, value, 0]))
        if reply.payload != b"\x01\x17":
            raise FrameError("unexpected feedback acknowledgement")

#!/usr/bin/env python3
"""TheMoleLabs legacy RS485 bench test runner, v0.3.1-draft.
Standalone Python 3.9+; pyserial required for real hardware only.
Use only owned isolated bench readers with dummy credentials, no actuators.
"""
from dataclasses import dataclass, field
from typing import Optional

IDLE = bytes.fromhex("0701050100000306")  # Address-1 reference
def idle_payload(address: int) -> bytes:
    """Exact idle layout observed at addresses 1–4."""
    if not 1 <= address <= 15:
        raise FrameError("invalid reader address in idle response")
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


class BusPacer:
    """Shared minimum quiet time after each transaction, including failure."""
    def __init__(self, delay=0.05, sleep=None, clock=None):
        self.delay = delay
        self.sleep = sleep or time.sleep
        self.clock = clock or time.monotonic
        self.last = None

    def before(self):
        if self.last is not None:
            remaining = self.delay - (self.clock() - self.last)
            if remaining > 0:
                self.sleep(remaining)

    def after(self):
        self.last = self.clock()


class Reader:
    def __init__(self, serial_port, address=1, pacer=None):
        self.port = serial_port
        self.address = address
        self.sequence = 1
        self.pacer = pacer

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
        if self.pacer:
            self.pacer.before()
        try:
            return self._exchange(command, payload)
        finally:
            if self.pacer:
                self.pacer.after()

    def _exchange(self, command, payload):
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

    def feedback(self, value, led=0):
        """Bounded bench feedback; explicit K1104 LED selector is separate."""
        if value not in (0, 4, 5, 8, 9, 12, 13, 0x21, 0x45, 0x49, 0x4d) or led not in range(4):
            raise ValueError("feedback value not in bench test set")
        reply = self.exchange(1, bytes([6, 0x17, 0, 0, value, led]))
        if reply.payload != b"\x01\x17":
            raise FrameError("unexpected feedback acknowledgement")

    def cancel_buzzer(self):
        reply = self.exchange(1, b"\x03\x16\xff")
        if reply.payload != b"\x01\x16":
            raise FrameError("unexpected cancel acknowledgement")

import argparse
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import statistics
import time

VERSION = "0.3.1-draft"
DUMMY_PIN = "0246"
POLL_WAIT = 0.05
KNOWN_ERRORS = (FrameError, TimeoutError, OSError)

def identify_profile(version):
    v = (version or "").upper().split("BUILD")[0].strip()
    if v.startswith("DS-K1104"):
        return "k1104", None if "/" in v else v.endswith("K")
    if v == "DS-K1107M":
        return "unknown", False
    if v.startswith(("DS-K1107A", "DS-K1108")):
        return "legacy-feedback", v.endswith("K")
    return "unknown", None


def now():
    return datetime.now(timezone.utc).isoformat()

class Report:
    def __init__(self, args):
        self.data = {
            "schema": 2, "runner": VERSION, "started": now(),
            "finished": None, "mode": "hardware", "port": args.port,
            "address": args.address, "baud": 19200, "framing": "8N1",
            "profile": ("bus-performance" if getattr(args,"bus_performance",False)
                        else "bus-only" if getattr(args,"bus_only",False)
                        else "automatic" if args.auto_only else "guided"),
            "poll_count": args.polls, "poll_delay_s": getattr(args, "delay_ms", 50) / 1000,
            "timeout_s": getattr(args, "timeout", 0.5),
            "reader_version": None, "feedback_profile": "unknown", "keypad": None, "complete": False, "results": []
        }

    def record(self, name, status, **details):
        result = dict(test=name, status=status, **details)
        self.data["results"].append(result)
        print(f"  [{status:14}] {name}", flush=True)
        for k, v in details.items():
            print(f"             {k}: {v}", flush=True)

    def save(self, out):
        self.data["finished"] = now()
        counts = Counter(x["status"] for x in self.data["results"])
        for child in self.data.get("readers", {}).values():
            counts.update(x["status"] for x in child["results"])
            child["summary"] = dict(Counter(x["status"] for x in child["results"]))
            child["finished"] = self.data["finished"]
        self.data["summary"] = dict(counts)
        # Exclusive create: never silently overwrite prior evidence.
        with out.open("x", encoding="utf-8") as f:
            json.dump(self.data, f, indent=2, ensure_ascii=True)
            f.write("\n")
        print("\nSummary:", self.data["summary"])
        print("JSON results:", out.resolve())

class Bench:
    def __init__(self, reader, report, sleep=time.sleep, clock=time.monotonic):
        self.r = reader
        self.report = report
        self.sleep = sleep
        self.clock = clock
        self.delay = report.data.get("poll_delay_s", POLL_WAIT)

    def rec(self, *a, **kw):
        self.report.record(*a, **kw)

    def run_case(self, name, test):
        try:
            test()
        except KNOWN_ERRORS as e:
            self.rec(name, "FAIL", error=type(e).__name__)
        except ValueError as e:
            self.rec(name, "FAIL", error=type(e).__name__)

    def poll(self):
        res = self.r.exchange(0x10, b"\x02\x00")
        # Recognise known baseline only. A different valid payload is not
        # classified as an idle report or as a credential by inference.
        return res, parse_poll(res)

    def idle(self):
        res, event = self.poll()
        return event is None

    def wait_idle(self, seconds=12):
        end = self.clock() + seconds
        while self.clock() < end:
            if self.idle():
                return True
            self.sleep(self.delay)
        return False

    def initialise(self, retries=1):
        for attempt in range(1, retries+1):
            try:
                self.r.handshake()
                self.rec("A01 handshake", "PASS", attempts=attempt)
                break
            except KNOWN_ERRORS as exc:
                if attempt == retries:
                    self.rec("A01 handshake", "FAIL", attempts=attempt,
                             error=type(exc).__name__)
                    return False
                self.sleep(max(self.delay, .1))
        try:
            version = self.r.version()
            if not version or any(not 32 <= ord(c) <= 126 for c in version):
                raise FrameError("non-printable version")
            self.report.data["reader_version"] = version
            profile, keypad = identify_profile(version)
            self.report.data.update(feedback_profile=profile, keypad=keypad)
            self.rec("A02 firmware identification", "PASS", version=version,
                     feedback_profile=profile, keypad=keypad)
        except KNOWN_ERRORS:
            self.rec("A02 firmware identification", "FAIL",
                     note="Version payload not recognised; continuing with polling")
        if not self.wait_idle():
            self.rec("A03 clean initial idle", "FAIL")
            return False
        self.rec("A03 clean initial idle", "PASS")
        return True

    def baseline(self, count):
        times, device_sequences = [], []
        idle = events = timeouts = invalid = 0
        first_host = self.r.sequence
        for i in range(count):
            start = self.clock()
            try:
                res, event = self.poll()
                times.append((self.clock() - start) * 1000)
                device_sequences.append(res.sequence)
                if event is None:
                    idle += 1
                else:
                    events += 1
            except TimeoutError:
                timeouts += 1
            except FrameError:
                invalid += 1
            if (i+1) % 50 == 0:
                print(f"    Polling: {i+1}/{count}", flush=True)
            self.sleep(self.delay)
        self.rec("A04 baseline idle polling",
                 "PASS" if idle == count else "FAIL",
                 sent=count, idle=idle, unexpected_events=events,
                 timeouts=timeouts, invalid_frames=invalid,
                 latency_mean_ms=round(statistics.mean(times), 2) if times else None,
                 latency_median_ms=round(statistics.median(times), 2) if times else None,
                 latency_max_ms=round(max(times), 2) if times else None,
                 note="Host-observed transaction time, not wire latency")
        wraps = sum(a == 255 and b == 0 for a,b in zip(device_sequences,device_sequences[1:]))
        increments = sum((a+1)&255 == b for a,b in zip(device_sequences,device_sequences[1:]))
        self.rec("A05 independent reader sequence", "OBSERVED",
                 valid_replies=len(device_sequences), consecutive_increments=increments,
                 observed_wraps=wraps, host_sequence_start=first_host)

    def sequence(self):
        # Explicit repeat and jump including 255 -> 0.
        series = [6,6,200,255,0,1]
        passed = 0
        for seq in series:
            self.r.sequence = seq
            if self.idle():
                passed += 1
            self.sleep(self.delay)
        self.rec("A06 host sequence repeat/jump/wrap",
                 "PASS" if passed == len(series) else "FAIL",
                 accepted=passed, attempts=len(series))

    def rejection(self, wrong_address=False):
        name = "A08 wrong-address silence" if wrong_address else "A07 bad-CRC silence"
        seq = self.r.sequence
        self.r.sequence = (seq + 1) & 255
        addr = self.r.address
        if wrong_address:
            addr = 2 if addr == 1 else 1
        packet = request(seq, addr, 0x10, b"\x02\x00")
        if not wrong_address:
            packet = packet[:-1] + bytes([packet[-1] ^ 1])
        port = self.r.port
        if self.r.pacer:
            self.r.pacer.before()
        port.reset_input_buffer()
        if port.write(packet) != len(packet):
            raise OSError("short write")
        port.flush()
        silence = not bool(port.read(1))
        if self.r.pacer:
            self.r.pacer.after()
        # Drain any unexpected response window, then resume normal polling.
        self.sleep(0.3)
        port.reset_input_buffer()
        recovered = self.idle()
        self.rec(name, "PASS" if silence and recovered else "FAIL",
                 no_bytes_received=silence, valid_idle_afterwards=recovered,
                 observation_window_s=port.timeout)

    def pause(self, seconds):
        if not self.wait_idle():
            self.rec(f"A09 recovery after {seconds}s pause", "FAIL",
                     note="Reader not idle before pause")
            return
        print(f"    Pausing for {seconds}s; do not present credentials. Observe LED.", flush=True)
        self.sleep(seconds)
        # Deliberately no handshake between pause and first poll.
        valid = 0
        first = False
        for i in range(10):
            try:
                good = self.idle()
                if i == 0:
                    first = good
                valid += int(good)
            except KNOWN_ERRORS:
                pass
            self.sleep(self.delay)
        self.rec(f"A09 recovery after {seconds}s pause",
                 "PASS" if first and valid == 10 else "FAIL",
                 first_poll_idle=first, valid_idle=valid, attempts=10,
                 handshake_sent=False)
        if valid < 10:
            self.r.handshake()  # separate recovery, never counted in pause result

    def automated(self, count, retries=1):
        if not self.initialise(retries):
            return False
        self.run_case("A04 baseline idle polling", lambda: self.baseline(count))
        self.additional_automated(shared=False)
        return True

    def additional_automated(self, shared=False):
        self.run_case("A06 host sequence repeat/jump/wrap", self.sequence)
        self.run_case("A07 bad-CRC silence", self.rejection)
        if shared:
            self.rec("A08 wrong-address silence", "NOT APPLICABLE",
                     note="Not sent on a shared bus")
        else:
            self.run_case("A08 wrong-address silence", lambda: self.rejection(True))
        for seconds in (10,30):
            self.run_case(f"A09 recovery after {seconds}s pause", lambda s=seconds:self.pause(s))
        self.run_case("A10 repeat handshake", self.repeat_handshake)
        return True

    def repeat_handshake(self):
        self.r.handshake()
        self.rec("A10 repeat handshake", "PASS" if self.idle() else "FAIL")

    def prompt(self, text):
        print("\n" + text)
        while True:
            choice = input("Enter to run, S to skip: ").strip().lower()
            if not choice:
                return True
            if choice == "s":
                return False

    def ready(self):
        # Restore from user-prompt pause; never clear unseen reports.
        self.r.handshake()
        return self.wait_idle()

    def wait_event(self, kind, seconds=20):
        end = self.clock() + seconds
        while self.clock() < end:
            _, event = self.poll()
            if event is not None:
                if event.kind != kind:
                    raise FrameError("unexpected event type")
                return event
            self.sleep(self.delay)
        return None

    def input_test(self, name, kind, text, expected=None, expire=False):
        if not self.prompt(text):
            self.rec(name, "SKIP")
            return
        if not self.ready():
            self.rec(name, "FAIL", note="Could not establish a clean idle state")
            return
        print("    READY — perform the action now (20s window).", flush=True)
        event = self.wait_event(kind)
        if event is None:
            self.rec(name,"FAIL",note="No expected event within 20s")
            return
        match = expected is None or event.value == expected
        if expire:
            start = self.clock()
            reports = 1
            last = 0.0
            idle_at = None
            while self.clock() - start < 12:
                self.sleep(self.delay)
                _, another = self.poll()
                if another is None:
                    idle_at = self.clock() - start
                    break
                if another != event:
                    self.rec(name,"FAIL",note="A different report arrived during expiry test")
                    return
                last = self.clock() - start
                reports += 1
            self.rec(name, "PASS" if idle_at is not None and match else "FAIL",
                     kind=kind, repeats=reports, last_report_s=round(last,3),
                     first_idle_s=round(idle_at,3) if idle_at is not None else None,
                     note="Measured from first observed report; not a fixed reader timer")
        else:
            self.r.acknowledge_credential()
            after = [self.idle()]
            for _ in range(9):
                self.sleep(self.delay)
                after.append(self.idle())
            self.rec(name, "PASS" if match and all(after) else "FAIL",
                     kind=kind, length=len(event.value),
                     matches_dummy=match if expected is not None else None,
                     clear_ack=True, idle_polls=sum(after), attempts=len(after))
        # Nothing from event.value written to console or report.

    def feedback_test(self, name, value, expected, led=0):
        if not self.prompt(f"{name}: observe reader during the next 4 seconds. Expected reference: {expected}."):
            self.rec(name, "SKIP")
            return
        if not self.ready():
            self.rec(name,"FAIL",note="Could not establish clean idle")
            return
        self.r.feedback(value, led)
        end = self.clock() + 4
        idle = total = 0
        while self.clock() < end:
            idle += int(self.idle())
            total += 1
            self.sleep(self.delay)
        while True:
            observed = input("Observed expected effect? Y / N / U (unsure): ").strip().lower()
            if observed in ("y","n","u"):
                break
        self.rec(name, "PASS" if observed=="y" and idle==total else
                 "FAIL" if idle!=total else "DIFFERENT" if observed=="n" else "OBSERVED",
                 command_value=f"{value:02X}", led_selector=led, ack=True,
                 operator_observation={"y":"expected","n":"different","u":"unsure"}[observed],
                 idle_polls=idle, attempts=total)

    def guided(self, desfire=False):
        print("\nM00: During the 30-second automatic pause, did the reader begin flashing red?")
        while True:
            choice = input("Y / N / U (unsure/not observed): ").strip().lower()
            if choice in ("y", "n", "u"):
                break
        self.rec("M00 offline LED", "OBSERVED", operator_observation={
            "y": "flashed red", "n": "did not flash red", "u": "unsure or not observed"}[choice],
            note="Visual observation only; exact onset not measured")
        cases = [
            ("M01 dummy RFID and clear", "rfid", "Use a dedicated dummy RFID card. Present once and immediately remove.", None, False),
            ("M02 dummy RFID repeat without clear", "rfid", "Present the dummy card once, remove immediately; do not present again.", None, True),
            ("M03 dummy PIN and clear", "pin", f"Enter the dummy PIN {DUMMY_PIN} then #. Do not use a real PIN.", DUMMY_PIN, False),
            ("M04 dummy PIN expiry", "pin", f"Enter dummy PIN {DUMMY_PIN} then # once; wait for expiry.", DUMMY_PIN, True),
            ("M05 keypad separator and clear", "pin", "Enter dummy sequence 12*34# once.", "12:34", False),
            ("M07 single digit PIN", "pin", "Enter dummy sequence 7# once.", "7", False),
            ("M08 ten digit PIN", "pin", "Enter dummy sequence 0123456789# once.", "0123456789", False),
            ("M09 six digit PIN", "pin", "Enter dummy sequence 024680# once.", "024680", False),
        ]
        keypad = self.report.data["keypad"]
        if keypad is None:
            answer = self.choice("Does this physical reader have a keypad? Y/N/U: ", ("y","n","u"))
            keypad = {"y": True, "n": False, "u": None}[answer]
            self.report.data["keypad"] = keypad
        for name, kind, text, expected, expire in cases:
            if kind == "pin" and keypad is not True:
                self.rec(name,"NOT APPLICABLE" if keypad is False else "SKIP",
                         note="No confirmed keypad")
                continue
            self.run_case(name, lambda n=name,k=kind,t=text,e=expected,x=expire:
                          self.input_test(n,k,t,e,x))
        profile = self.report.data["feedback_profile"]
        if profile == "k1104":
            feedback = [(0,1,"silent, brief red"),(0,2,"silent, brief blue"),
                        (0,3,"silent, both colours briefly"),
                        (5,1,"one beep and red"),(9,2,"two beeps and blue"),
                        (13,3,"three beeps and both colours")]
        elif profile == "legacy-feedback":
            feedback = [(4,0,"silent, flashing green"),(8,0,"silent, brief green then red"),
                        (12,0,"silent, flashing red then red"),
                        (5,0,"one beep; green may flash"),(9,0,"two beeps; brief green"),
                        (13,0,"three beeps; red")]
        else:
            feedback = []
            self.rec("M06 feedback","SKIP",note="Unknown model; no verified profile")
        for value, led, expectation in feedback:
            name = f"M06 feedback 0x{value:02X} LED {led}"
            self.run_case(name,lambda n=name,v=value,e=expectation,l=led:
                          self.feedback_test(n,v,e,l))
        if feedback:
            for value, expectation in [(0x45,"one fast beep"),
                                       (0x49,"two fast beeps"),(0x4d,"three fast beeps")]:
                name=f"M10 fast buzzer 0x{value:02X}"
                self.run_case(name,lambda n=name,v=value,e=expectation:
                              self.feedback_test(n,v,e))
            self.run_case("M11 buzzer cancellation",self.cancel_test)
        if keypad is True:
            self.run_case("M12 card then PIN interaction",lambda:self.interaction("rfid"))
            self.run_case("M13 PIN then card interaction",lambda:self.interaction("pin"))
        self.run_case("M14 physical tamper observation",self.tamper_test)
        if desfire:
            self.run_case("M15 DESFire detection",self.desfire_test)

    def choice(self, question, allowed):
        while True:
            answer = input(question).strip().lower()
            if answer in allowed:
                return answer

    def observe_idle(self, seconds):
        end = self.clock() + seconds
        idle = total = 0
        while self.clock() < end:
            idle += int(self.idle())
            total += 1
            self.sleep(self.delay)
        return idle,total

    def cancel_test(self):
        name="M11 buzzer cancellation"
        if not self.prompt("Eight normal beeps requested; cancel after about 0.5 s. Observe sound."):
            self.rec(name,"SKIP"); return
        if not self.ready():
            raise FrameError("not idle")
        self.r.feedback(0x21)
        self.sleep(.5)
        self.r.cancel_buzzer()
        idle,total=self.observe_idle(4)
        answer=self.choice("Did beeping stop early? Y/N/U: ",("y","n","u"))
        self.rec(name,"FAIL" if idle!=total else {"y":"PASS","n":"DIFFERENT","u":"OBSERVED"}[answer],
                 start_ack=True,cancel_ack=True,operator_observation=answer,
                 idle_polls=idle,attempts=total,
                 note="Physical stop is not inferred from ACK")

    def interaction(self, first_kind):
        name="M12 card then PIN interaction" if first_kind=="rfid" else "M13 PIN then card interaction"
        first,second=("card","dummy PIN 0246 then #") if first_kind=="rfid" else ("dummy PIN 0246 then #","card")
        if not self.prompt(f"Present {first} once, then wait for the instruction to present {second}."):
            self.rec(name,"SKIP"); return
        if not self.ready():
            raise FrameError("not idle")
        print("READY — perform first action.",flush=True)
        event=self.wait_event(first_kind)
        if event is None:
            self.rec(name,"FAIL",note="First event not observed"); return
        print(f"NOW present {second} immediately, once only.",flush=True)
        start=self.clock(); seen=set(); repeats=0; idle_at=None
        while self.clock()-start<12:
            _,other=self.poll()
            if other is None:
                if idle_at is None: idle_at=round(self.clock()-start,3)
            else:
                seen.add(other.kind)
                if other==event: repeats+=1
            self.sleep(self.delay)
        second_kind="pin" if first_kind=="rfid" else "rfid"
        operator=self.choice("Did you perform the second action in time? Y/N/U: ",("y","n","u"))
        self.rec(name,"OBSERVED",first_kind=first_kind,second_kind_seen=second_kind in seen,
                 initial_repeats=repeats,first_idle_s=idle_at,operator_confirmed=operator,
                 note="No clear sent; absence of second report is not proof of lost input")

    def tamper_test(self):
        name="M14 physical tamper observation"
        if not self.prompt("If accessible without disassembly, release and restore the tamper switch/mount during 10 s. No electrical tests."):
            self.rec(name,"SKIP"); return
        if not self.ready():
            raise FrameError("not idle")
        print("READY — release and restore now.",flush=True)
        end=self.clock()+10; idle=other=errors=0
        while self.clock()<end:
            try:
                res=self.r.exchange(0x10,b"\x02\x00")
                if res.payload==idle_payload(self.r.address): idle+=1
                else: other+=1
            except KNOWN_ERRORS: errors+=1
            self.sleep(self.delay)
        answer=self.choice("Was tamper physically exercised? Y/N/U: ",("y","n","u"))
        self.rec(name,"OBSERVED",idle=idle,non_idle=other,errors=errors,operator_confirmed=answer,
                 note="Non-idle reply not classified as tamper; dedicated wire is not tested")

    def desfire_test(self):
        name="M15 DESFire detection"
        if not self.prompt("Present a dedicated dummy DESFire card once. No card programming or authentication is attempted."):
            self.rec(name,"SKIP"); return
        if not self.ready():
            raise FrameError("not idle")
        print("READY — present DESFire card now.",flush=True)
        event=self.wait_event("rfid")
        if event is not None:
            self.r.acknowledge_credential()
        self.rec(name,"OBSERVED",rfid_reported=event is not None,
                 length=len(event.value) if event else None,
                 clear_ack=True if event else None,
                 note="Detection alone does not establish DESFire authentication or secure credential support")

def bus_baseline(benches, count, report, label="B01 shared-bus baseline",
                 delay=None, stress=False):
    """Interleave one outstanding request at a time; keep per-address evidence."""
    stats={a:dict(idle=0,events=0,timeouts=0,invalid=0,io_errors=0,
                  times=[],seqs=[]) for a in benches}
    starts={a:b.r.sequence for a,b in benches.items()}
    start=time.monotonic()
    for i in range(count):
        for a,b in benches.items():
            d=stats[a]
            t=b.clock()
            try:
                res,event=b.poll()
                d["times"].append((b.clock()-t)*1000)
                d["seqs"].append(res.sequence)
                d["idle" if event is None else "events"]+=1
            except TimeoutError: d["timeouts"]+=1
            except FrameError: d["invalid"]+=1
            except OSError: d["io_errors"]+=1
            b.sleep(b.delay if delay is None else delay)
        if (i+1)%50==0:
            print(f"    Shared polls: {i+1}/{count} per reader",flush=True)
    total=0
    for a,b in benches.items():
        d=stats[a]; times=d.pop("times"); seqs=d.pop("seqs")
        total+=d["idle"]
        target=report if stress else b.report
        test=f"{label} ID {a}"
        target.record(test,"PASS" if d["idle"]==count else
                      "DIFFERENT" if stress else "FAIL",
                      address=a,attempted=count,**d,
                      spacing_s=b.delay if delay is None else delay,
                      latency_mean_ms=round(statistics.mean(times),2) if times else None,
                      latency_median_ms=round(statistics.median(times),2) if times else None,
                      latency_max_ms=round(max(times),2) if times else None,
                      note="Host-observed transaction time including any pacing wait")
        if not stress:
            b.rec("A05 independent reader sequence","OBSERVED",
                  valid_replies=len(seqs),
                  consecutive_increments=sum((x+1)&255==y for x,y in zip(seqs,seqs[1:])),
                  observed_wraps=sum(x==255 and y==0 for x,y in zip(seqs,seqs[1:])),
                  host_sequence_start=starts[a])
    report.record(label,"PASS" if total==count*len(benches) else
                  "DIFFERENT" if stress else "FAIL",
                  attempted=count*len(benches),idle=total,
                  elapsed_s=round(time.monotonic()-start,3),
                  stress_test=stress)
    return total==count*len(benches)


def bus_performance(benches, report):
    """Silent timing-only sweep; deliberately short delays restored on exit."""
    if len(benches)<2:
        report.record("B02 timing sweep","NOT APPLICABLE",note="Requires at least two online readers")
        return False
    pacer=next(iter(benches.values())).r.pacer
    original=pacer.delay
    completed=True
    try:
        for ms,order in [(50,list(benches)),(30,list(benches)),(10,list(benches)),
                         (10,list(reversed(benches))),(50,list(benches))]:
            pacer.delay=ms/1000
            ordered={a:benches[a] for a in order}
            print(f"\nTiming sweep: {ms} ms / order {order}",flush=True)
            # Re-establish session at a conservative delay prior to each phase.
            pacer.delay=max(.05,original)
            ready={}
            for a,b in ordered.items():
                try:
                    b.r.handshake()
                    ready[a]=b
                except KNOWN_ERRORS as e:
                    report.record("B02 sweep handshake","FAIL",address=a,error=type(e).__name__)
            if len(ready)!=len(ordered):
                report.record("B02 timing sweep","SKIP",note="Phase skipped: incomplete bus availability")
                completed=False
                continue
            pacer.delay=ms/1000
            bus_baseline(ready,50,report,
                         f"B02 timing {ms} ms order {','.join(map(str,order))}",
                         delay=ms/1000,stress=ms<50)
    finally:
        pacer.delay=original
    return completed


def power_cycle(benches, report, target):
    """Operator-assisted isolated-reader interruption; time is host-observed."""
    b=benches[target]; peers={a:x for a,x in benches.items() if a!=target}
    name="B03 power-cycle recovery"
    if not b.prompt(f"Power-cycle reader ID {target} only. Leave other readers connected."):
        report.record(name,"SKIP",address=target); return
    if not b.ready():
        report.record(name,"FAIL",address=target,note="Target not idle"); return
    input(f"Disconnect power to ID {target}, then press Enter (keep it disconnected): ")
    misses=0; other_errors=0; peer_ok=0
    peer_last={}; peer_gap=[]
    def poll_peers():
        nonlocal other_errors,peer_ok
        for a,p in peers.items():
            t=time.monotonic()
            if a in peer_last: peer_gap.append((t-peer_last[a])*1000)
            peer_last[a]=t
            try:
                if p.idle(): peer_ok+=1
                else: other_errors+=1
            except KNOWN_ERRORS: other_errors+=1
    for i in range(5):
        poll_peers()
        try: b.poll()
        except TimeoutError: misses+=1
        except KNOWN_ERRORS: other_errors+=1
    print("Offline check complete.",flush=True)
    if not misses:
        report.record(name,"OBSERVED",address=target,offline_confirmed=False,
                      note="No missing response observed; not a verified power cycle")
        input("Restore reader power if disconnected, then press Enter: ")
        return
    input(f"Restore power to ID {target}, then immediately press Enter: ")
    started=time.monotonic(); recovered=False; attempts=0
    while time.monotonic()-started<30:
        poll_peers()
        attempts+=1
        try:
            b.r.handshake()
            if b.idle():
                recovered=True; break
        except KNOWN_ERRORS: pass
        # Limit recovery attempts without blocking peer polling for a long sleep.
        until=time.monotonic()+.3
        while time.monotonic()<until:
            if peers: poll_peers()
            else: time.sleep(.05)
    elapsed=round(time.monotonic()-started,3)
    ok=0
    if recovered:
        for _ in range(100):
            poll_peers()
            try: ok+=int(b.idle())
            except KNOWN_ERRORS: pass
    report.record(name,"PASS" if recovered and ok==100 and other_errors==0 else "FAIL",
                  address=target,offline_timeouts=misses,recovered=recovered,
                  recovery_attempts=attempts,operator_to_recovery_s=elapsed,
                  post_recovery_idle=ok,peer_idle=peer_ok,peer_errors=other_errors,
                  peer_max_poll_gap_ms=round(max(peer_gap),2) if peer_gap else None,
                  note="Operator-dependent timing; prompts suspend bus polling; not boot duration")


def run_hardware(port, args, report, addresses):
    from types import SimpleNamespace
    shared=len(addresses)>1 or args.discovery
    pacer=BusPacer(args.delay_ms/1000)
    if not shared:
        if args.bus_performance:
            raise ValueError("performance requires a shared bus")
        b=Bench(Reader(port,addresses[0],pacer),report)
        if b.automated(args.polls,args.retries):
            if not args.auto_only: b.guided(args.desfire)
            if args.power_cycle: power_cycle({addresses[0]:b},report,addresses[0])
            report.data["complete"]=True
        else:
            report.record("Remaining tests","SKIP",note="Baseline setup failed")
        return
    report.data["readers"]={}
    benches={}
    for a in addresses:
        child=Report(SimpleNamespace(**{**vars(args),"address":a}))
        report.data["readers"][str(a)]=child.data
        b=Bench(Reader(port,a,pacer),child)
        print(f"\n=== Reader ID {a} ===",flush=True)
        try:
            if args.discovery:
                # Missing addresses are expected, but do not hide corrupt frames.
                found=False
                for attempt in range(1,args.retries+1):
                    try:
                        b.r.handshake()
                        found=True
                        break
                    except TimeoutError:
                        pass
                child.record("D01 discovery","OBSERVED",responded=found,attempts=attempt)
                if not found:
                    child.data["complete"]=True
                    continue
            if b.initialise(args.retries): benches[a]=b
            else: child.record("Remaining tests","SKIP",note="Setup failed")
        except KNOWN_ERRORS as e:
            child.record("Reader setup","FAIL",error=type(e).__name__)
    if not benches:
        report.record("Bus setup","FAIL",note="No reader available")
        return
    # Performance is an exclusive workflow, regardless of the other flags.
    # A sweep already includes a 50 ms control phase and recovery phase.
    if args.bus_performance:
        sweep_complete=bus_performance(benches,report)
        for b in benches.values():
            b.report.data["complete"]=bool(sweep_complete)
        report.data["complete"]=bool(sweep_complete) and all(
            c["complete"] for c in report.data["readers"].values())
        return
    bus_baseline(benches,args.polls,report)
    for a,b in benches.items():
        print(f"\n=== Reader ID {a}: remaining tests ===",flush=True)
        if not args.bus_only:
            print("Other readers are not continuously polled during individual tests or prompts.",flush=True)
            try:
                b.additional_automated(shared=True)
                if not args.auto_only: b.guided(args.desfire)
            except KNOWN_ERRORS as exc:
                b.rec("Remaining individual tests","FAIL",error=type(exc).__name__)
                continue
        b.report.data["complete"]=True
    if args.power_cycle:
        target=args.power_cycle_id
        if target is None:
            target=int(input(f"Reader ID to power-cycle {list(benches)}: ").strip())
        if target not in benches:
            report.record("B03 power-cycle recovery","SKIP",note="Target not online")
        else: power_cycle(benches,report,target)
    report.data["complete"]=bool(benches) and all(c["complete"] for c in report.data["readers"].values())


def address_list(value):
    try: items=[int(x.strip()) for x in value.split(",")]
    except ValueError: raise argparse.ArgumentTypeError("use comma-separated addresses")
    if not items or any(a not in range(1,16) for a in items) or len(set(items))!=len(items):
        raise argparse.ArgumentTypeError("unique addresses 1–15 required")
    return items


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", help="COM4 or other serial port")
    group=parser.add_mutually_exclusive_group()
    group.add_argument("--address", "--id", type=int, choices=range(1,16))
    group.add_argument("--addresses", type=address_list, help="comma-separated IDs, e.g. 1,2,4")
    group.add_argument("--discovery", action="store_true", help="probe IDs 1–15 on isolated bus")
    parser.add_argument("--delay-ms", type=float, default=50, help="minimum gap after exchanges")
    parser.add_argument("--timeout", type=float, default=.5, help="serial read timeout in seconds")
    parser.add_argument("--retries", type=int, default=3, help="handshake attempts")
    parser.add_argument("--bus-only", action="store_true", help="shared baseline only; no individual cases")
    parser.add_argument("--bus-performance", action="store_true", help="silent standalone 50/30/10 ms sweep; no guided or baseline tests")
    parser.add_argument("--power-cycle", action="store_true", help="optional guided power cycle")
    parser.add_argument("--power-cycle-id", type=int, choices=range(1,16))
    parser.add_argument("--desfire", action="store_true", help="optional guided card detection (not authentication)")
    parser.add_argument("--polls", type=int, default=300, help="baseline polls (default 300)")
    parser.add_argument("--auto-only", "--automatic-only", action="store_true", help="skip all human interaction tests")
    parser.add_argument("--isolated-bench", action="store_true",
                        help="confirm owned bench readers only, disconnected from any live access controls")
    parser.add_argument("--out", type=Path, help="new JSON file path (default: alongside this script)")
    parser.add_argument("--self-test", action="store_true", help="offline simulated checks; no serial hardware")
    args = parser.parse_args()
    if args.self_test:
        return self_test()
    if not args.port:
        parser.error("--port is required")
    if args.polls < 1:
        parser.error("--polls must be positive")
    if not (0 <= args.delay_ms <= 5000) or not (.05 <= args.timeout <= 10) or not 1 <= args.retries <= 10:
        parser.error("invalid timing or retry setting")
    addresses=args.addresses or (list(range(1,16)) if args.discovery else [args.address or 1])
    shared=len(addresses)>1 or args.discovery
    if args.bus_only and not shared:
        parser.error("--bus-only requires multiple addresses or --discovery")
    if args.bus_performance and not shared:
        parser.error("--bus-performance requires multiple addresses")
    if args.bus_performance and (args.power_cycle or args.desfire):
        parser.error("--bus-performance is standalone; no power-cycle or DESFire tests")
    if args.bus_performance:
        args.bus_only=True
        args.auto_only=True
    if args.auto_only and (args.power_cycle or args.desfire):
        parser.error("guided options cannot be combined with --automatic-only")
    if args.bus_only and args.desfire:
        parser.error("--desfire requires individual guided cases")
    if args.power_cycle_id is not None and not args.power_cycle:
        parser.error("--power-cycle-id requires --power-cycle")
    if args.power_cycle_id is not None and args.power_cycle_id not in addresses:
        parser.error("--power-cycle-id must be among the selected addresses")
    args.address=addresses[0] if not shared else None
    args.addresses=addresses
    if not args.isolated_bench:
        parser.error("confirm --isolated-bench after disconnecting live equipment")
    out = args.out or (Path(__file__).resolve().parent / f"hikvision_{'bus' if shared else 'reader'+str(args.address)}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json")
    if out.exists():
        parser.error("output file exists; select a new --out path")
    try:
        import serial
    except ImportError:
        parser.exit(2, "Install dependency: python -m pip install pyserial\n")
    report = Report(args)
    report.data["addresses"]=addresses
    print(f"TheMoleLabs reader test {VERSION} | {args.port}, IDs {addresses}, 19200 8N1")
    print(f"Spacing {args.delay_ms:g} ms | timeout {args.timeout:g}s | handshake attempts {args.retries}")
    if args.bus_performance:
        print("PERFORMANCE ONLY: handshake, version, and polls. No guided tests or feedback commands.",flush=True)
    else:
        print("Leave reader idle during automatic checks; use only dummy credentials when prompted.")
    if not args.auto_only and not args.bus_only:
        print("During the 30-second automatic pause, note whether the red LED begins flashing.")
    print("Reports contain no raw frames or credential values.")
    try:
        with serial.Serial(args.port,19200,timeout=args.timeout,write_timeout=.5) as port:
            run_hardware(port,args,report,addresses)
    except KeyboardInterrupt:
        report.record("Run interrupted","SKIP",note="Partial report")
    except (EOFError, OSError, FrameError, TimeoutError, ValueError) as e:
        report.record("Run stopped","FAIL",error=type(e).__name__)
    finally:
        report.save(out)
    return 0 if report.data["complete"] and not report.data["summary"].get("FAIL") else 1

def self_test():
    """Exercise actual runner paths with a deterministic in-memory peer."""
    import contextlib
    import io
    from types import SimpleNamespace

    class Clock:
        t = 0.0
        def sleep(self, s): self.t += s
        def now(self): return self.t

    class Peer:
        timeout = .3
        def __init__(self, address=1):
            self.address = address
            self.rx = b""
            self.seq = 250
            self.pending = None
            self.remaining = 0
            self.corrupt_next = False
        def reset_input_buffer(self): self.rx = b""
        def flush(self): pass
        def read(self,n):
            # Fragment every read to exercise the exact-length reader.
            n = min(n,3)
            out,self.rx=self.rx[:n],self.rx[n:]
            return out
        def write(self, packet):
            if packet[2] != self.address or crc16(packet[:-2]) != int.from_bytes(packet[-2:],"little"):
                return len(packet)
            cmd = packet[4]
            if cmd == 0x12:
                p = b"\x01\x00"
            elif cmd == 0:
                p = b"\x28\xee"+b"SIMULATED-READER".ljust(32,b"\0")+b"\0"*7
            elif cmd == 0x10:
                p=idle_payload(self.address)
                if self.pending is not None and self.remaining:
                    kind,value=self.pending
                    data=value.encode("ascii")
                    n=len(data)
                    p=bytes([n+14,1,n+12,self.address,0,5,kind,n])+data+bytes.fromhex("00010107000000")
                    self.remaining-=1
            elif cmd == 1:
                sub=packet[7]
                p=bytes([1,sub])
                if sub==5:
                    self.pending=None
                    self.remaining=0
            else:
                return len(packet)
            body=bytes([0x42,self.seq,self.address,0,cmd|0x80,packet[1],0,-len(p)&255])+p+b"\x03"
            self.rx=body+crc16(body).to_bytes(2,"little")
            if self.corrupt_next:
                self.rx=self.rx[:-1]+bytes([self.rx[-1]^1])
                self.corrupt_next=False
            self.seq=(self.seq+1)&255
            return len(packet)

    def check(condition,label):
        if not condition:
            raise AssertionError(label)
        print("PASS:", label)

    args=SimpleNamespace(port="simulation",address=1,auto_only=False,polls=300)
    report=Report(args)
    report.data["mode"]="simulation"
    clock=Clock()
    peer=Peer()
    bench=Bench(Reader(peer),report,clock.sleep,clock.now)
    buffer=io.StringIO()
    with contextlib.redirect_stdout(buffer):
        completed=bench.automated(300)
    check(completed and not any(r["status"]=="FAIL" for r in report.data["results"]),
          "all automated runner cases pass simulated reader")
    base=next(r for r in report.data["results"] if r["test"]=="A04 baseline idle polling")
    check(base["idle"]==300,"300 validated polls")
    # Independent hardware-observed fixture, not built with idle_payload().
    fixture = Response(1,2,0x90,2,bytes.fromhex("0701050200000306"))
    check(parse_poll(fixture) is None,"hardware-observed address-2 idle payload")
    try:
        parse_poll(Response(1,2,0x90,2,bytes.fromhex("0701050100000306")))
    except FrameError:
        print("PASS: mismatched embedded idle address rejected")
    else:
        raise AssertionError("mismatched embedded idle address accepted")
    args2=SimpleNamespace(port="simulation",address=2,auto_only=True,polls=300)
    report2=Report(args2)
    clock2=Clock()
    bench2=Bench(Reader(Peer(address=2),address=2),report2,clock2.sleep,clock2.now)
    with contextlib.redirect_stdout(buffer):
        complete2=bench2.automated(300)
    check(complete2 and not any(r["status"]=="FAIL" for r in report2.data["results"]),
          "all automated cases pass simulated address-2 reader")
    wraps=next(r for r in report.data["results"] if r["test"]=="A05 independent reader sequence")
    check(wraps["observed_wraps"]>=1,"reader rollover observed")
    # Exercise guided event test and expiration on a simulated peer.
    bench.prompt=lambda _:True
    bench.ready=lambda:True
    secret="0000000042"  # synthetic fixture, never written in report
    peer.pending=(1,secret)
    peer.remaining=50
    with contextlib.redirect_stdout(buffer):
        bench.input_test("synthetic card", "rfid", "dummy")
    check(report.data["results"][-1]["status"]=="PASS" and peer.pending is None,
          "guided report clear")
    peer.pending=(2,DUMMY_PIN)
    peer.remaining=4
    with contextlib.redirect_stdout(buffer):
        bench.input_test("synthetic PIN expiry","pin","dummy",DUMMY_PIN,True)
    check(report.data["results"][-1]["status"]=="PASS" and report.data["results"][-1]["repeats"]==4,
          "guided repeat and expiry")
    check(secret not in json.dumps(report.data) and DUMMY_PIN not in json.dumps(report.data)
          and secret not in buffer.getvalue() and DUMMY_PIN not in buffer.getvalue(),
          "no credential data in report or diagnostic output")
    peer.corrupt_next=True
    with contextlib.redirect_stdout(buffer):
        bench.baseline(3)
    failed=report.data["results"][-2]
    check(failed["status"]=="FAIL" and failed["invalid_frames"]==1,
          "bad response CRC is detected and marked failed")
    check(request(1,1,0x12,b"\x02\0").hex().upper()=="2401010012FE0200031227",
          "known handshake vector")
    check(parse_poll(Response(1,4,0x90,2,bytes.fromhex("0701050400000306"))) is None,
          "hardware-observed address-4 idle payload")
    check(identify_profile("DS-K1107AMKbuild20220705")==("legacy-feedback",True)
          and identify_profile("DS-K1104M/MKbuild20201123")==("k1104",None)
          and identify_profile("DS-K1107AMbuild20220705")==("legacy-feedback",False),
          "model profile and ambiguous keypad detection")
    bench.r.feedback(5,1)
    bench.r.cancel_buzzer()
    check(True,"feedback and cancel ACK validation")
    c=Clock(); pace=BusPacer(.05,c.sleep,c.now)
    pace.after(); pace.before()
    check(abs(c.now()-.05)<1e-9,"shared minimum quiet period")

    class MultiPeer:
        timeout=.05
        def __init__(self,addresses):
            self.peers={a:Peer(a) for a in addresses}
            self.active=None
        def reset_input_buffer(self):
            for p in self.peers.values(): p.reset_input_buffer()
            self.active=None
        def flush(self): pass
        def write(self,packet):
            self.active=self.peers.get(packet[2])
            return self.active.write(packet) if self.active else len(packet)
        def read(self,n):
            return self.active.read(n) if self.active else b""

    def multi_args():
        return SimpleNamespace(port="simulation",address=None,auto_only=True,polls=6,
                    delay_ms=0,timeout=.05,retries=2,discovery=False,bus_only=True,
                    bus_performance=False,desfire=False,power_cycle=False,power_cycle_id=None)
    ma=multi_args(); mr=Report(ma)
    with contextlib.redirect_stdout(buffer):
        run_hardware(MultiPeer([1,2,4]),ma,mr,[1,2,4])
    check(mr.data["complete"] and mr.data["results"][0]["idle"]==18
          and all(x["complete"] for x in mr.data["readers"].values()),
          "three-address interleaved baseline through actual runner")
    ma=multi_args(); mr=Report(ma)
    with contextlib.redirect_stdout(buffer):
        run_hardware(MultiPeer([1,4]),ma,mr,[1,2,4])
    check(not mr.data["complete"] and mr.data["results"][0]["idle"]==12
          and not mr.data["readers"]["2"]["complete"]
          and mr.data["readers"]["1"]["complete"] and mr.data["readers"]["4"]["complete"],
          "failed handshake isolated; remaining readers still tested")
    check(all(x["test"]!="A08 wrong-address silence" for x in mr.data["readers"]["1"]["results"]),
          "bus-only multi-reader mode does not send wrong-address probes")
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        dest=Path(td)/"report.json"
        with contextlib.redirect_stdout(buffer): mr.save(dest)
        saved=json.loads(dest.read_text())
        check(saved["summary"]["FAIL"]>=1 and saved["readers"]["1"]["summary"]["PASS"]>=1,
              "multi-reader JSON aggregates child tests")
        try:
            with contextlib.redirect_stdout(buffer): mr.save(dest)
        except FileExistsError: print("PASS: report overwrite prevented")
        else: raise AssertionError("report overwritten")
    # A performance-only run must never enter baseline, keypad or feedback cases.
    from unittest.mock import patch
    ma=multi_args(); ma.bus_performance=True; ma.bus_only=False; ma.auto_only=False
    mr=Report(ma); mp=MultiPeer([1,2,4])
    def verified_sweep(bs, rep):
        rep.record("B02 simulated sweep","PASS",address_count=len(bs))
        return True
    with contextlib.redirect_stdout(buffer), patch(__name__+".bus_performance",side_effect=verified_sweep), \
         patch(__name__+".bus_baseline",side_effect=AssertionError("unexpected baseline")), \
         patch.object(Bench,"guided",side_effect=AssertionError("unexpected guided test")), \
         patch.object(Bench,"additional_automated",side_effect=AssertionError("unexpected individual tests")):
        run_hardware(mp,ma,mr,[1,2,4])
    check(mr.data["complete"] and mr.data["profile"]=="bus-performance"
          and [x["test"] for x in mr.data["results"]]==["B02 simulated sweep"],
          "performance mode is exclusive even without --bus-only")
    # Exercise full sweep with a fake clock and refuse non-read operations.
    ma=multi_args(); ma.bus_performance=True; mr=Report(ma); clock3=Clock()
    class SilentPeer(MultiPeer):
        def write(self,packet):
            if packet[4] not in (0,0x10,0x12):
                raise AssertionError("non-read command in performance mode")
            return super().write(packet)
    mp=SilentPeer([1,2,4]); pace=BusPacer(.05,clock3.sleep,clock3.now)
    bs={a:Bench(Reader(mp,a,pace),Report(SimpleNamespace(**{**vars(ma),"address":a})),
                 clock3.sleep,clock3.now) for a in [1,2,4]}
    with contextlib.redirect_stdout(buffer), patch("builtins.input",side_effect=AssertionError("unexpected prompt")):
        ok=bus_performance(bs,mr)
    check(ok and pace.delay==.05 and sum(x.get("attempted",0) for x in mr.data["results"]
          if "ID " not in x["test"])==750,
          "all five performance phases silent and original pacing restored")
    print("Offline simulation complete: physical reader behaviour not tested.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Read-only clear OSDP diagnostic; does not authenticate cards or set keys."""
import argparse
from pathlib import Path
import sys
import time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from hikvision_rs485.osdp import packet, parse_reply, raw_report, capabilities, OSDPError

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port",required=True)
    p.add_argument("--addresses",default="1")
    p.add_argument("--isolated-bench",action="store_true")
    p.add_argument("--compare-cards",action="store_true")
    a=p.parse_args()
    try: addresses=[int(x) for x in a.addresses.split(",")]
    except ValueError: p.error("use comma-separated addresses")
    if not addresses or len(set(addresses))!=len(addresses) or any(not 1<=x<=126 for x in addresses):
        p.error("unique nonbroadcast addresses required")
    if not a.isolated_bench: p.error("confirm isolated bench, no live access system")
    import serial
    results={}
    with serial.Serial(a.port,19200,timeout=.25,write_timeout=.5) as s:
        def exchange(addr,seq,cmd,data=b""):
            try:
                s.reset_input_buffer()
                wire=b"\xff"+packet(addr,seq,cmd,data)
                if s.write(wire)!=len(wire): return None
                s.flush()
                r=s.read(256)
                j=r.find(bytes([0x53,addr|0x80]))
                if j<0 or len(r)-j<8: return None
                n=int.from_bytes(r[j+2:j+4],"little")
                if n<8 or len(r)-j<n: return None
                return parse_reply(r[j:j+n],addr,seq)
            except (OSDPError,OSError):
                return None
            finally:
                time.sleep(.05)
        for addr in addresses:
            seq=0; acks=0; replies=0
            for _ in range(3):
                q=exchange(addr,seq,0x60)
                if q is not None:
                    replies+=1; acks+=q.code==0x40
                    seq=1 if seq==3 else seq+1
            print(f"Reader {addr}: {acks}/3 ACKs; {replies}/3 valid replies")
            if not replies: continue
            q=exchange(addr,seq,0x62,b"\x00")
            if q is not None:
                seq=1 if seq==3 else seq+1
                try: print("Capabilities:",capabilities(q))
                except OSDPError: print("Unexpected CAP response code:",hex(q.code))
            q=exchange(addr,seq,0x64)
            if q is not None and q.code==0x48 and len(q.data)==2:
                print("Local status (tamper, power):",tuple(q.data))
            if a.compare_cards:
                input(f"Reader {addr}: press Enter then present the SAME dummy card")
                seq=0; start=time.monotonic()
                while time.monotonic()-start<15:
                    q=exchange(addr,seq,0x60)
                    if q is None: continue
                    seq=1 if seq==3 else seq+1
                    if q.code==0x50:
                        try: results[addr]=raw_report(q)
                        except OSDPError: continue
                        print("Format, bits, bytes:",results[addr][:2],len(results[addr][2]))
                        print("Remove card"); break
                else: print("No valid card report")
        if a.compare_cards:
            print("All match:",len(set(results.values()))==1 if len(results)==len(addresses) else "INCOMPLETE")
    return 0

if __name__=="__main__":
    raise SystemExit(main())

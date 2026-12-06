#!/usr/bin/env python3
"""T1-09: decode a pppd `record` file without pppdump (not shipped in Debian 13's ppp).

Record format (pppd/utils.c): 1=sent data, 2=received data (each: 2-byte BE length + bytes),
3=sent EOF, 4=recv EOF, 5=time delta (4-byte BE, 1/10 s), 6=time delta (1 byte), 7=start time (4-byte BE time_t).
Per direction: reassembles HDLC frames (0x7E flags, 0x7D escapes), checks FCS-16 (RFC 1662), names the protocol.
Usage: ppp_record_decode.py <file.rec> [--frames N]   Self-test: ppp_record_decode.py --self-test
"""
import struct, sys

PROTO = {0xC021: "LCP", 0xC023: "PAP", 0xC223: "CHAP", 0x8021: "IPCP", 0x0021: "IP",
         0x002D: "VJ-comp", 0x002F: "VJ-uncomp", 0x80FD: "CCP", 0xC029: "CBCP"}

def fcs16(data):
    fcs = 0xFFFF
    for b in data:
        fcs ^= b
        for _ in range(8):
            fcs = (fcs >> 1) ^ 0x8408 if fcs & 1 else fcs >> 1
    return fcs  # good frame (incl. FCS bytes) -> 0xF0B8

def parse_record(buf):
    i, t, out = 0, 0.0, []
    while i < len(buf):
        c = buf[i]; i += 1
        if c in (1, 2):
            n = struct.unpack(">H", buf[i:i+2])[0]; i += 2
            out.append((t, "tx" if c == 1 else "rx", buf[i:i+n])); i += n
        elif c in (3, 4): out.append((t, "tx-eof" if c == 3 else "rx-eof", b""))
        elif c == 5: t += struct.unpack(">I", buf[i:i+4])[0] / 10; i += 4
        elif c == 6: t += buf[i] / 10; i += 1
        elif c == 7: i += 4
        else: raise ValueError(f"bad record type {c} at {i-1}")
    return out

def frames(stream):
    """Split a raw byte stream into unescaped HDLC frames (bytes between 0x7E flags)."""
    res, cur, esc, started = [], bytearray(), False, False
    for b in stream:
        if b == 0x7E:
            if started and cur: res.append(bytes(cur))
            cur, esc, started = bytearray(), False, True
        elif not started: continue          # pre-PPP bytes (e.g. modem chatter)
        elif b == 0x7D: esc = True
        else: cur.append(b ^ 0x20 if esc else b); esc = False
    return res

def describe(f):
    p = f[:-2]
    if p[:2] == b"\xff\x03": p = p[2:]       # address/control (may be compressed away)
    proto = p[0] if p and p[0] & 1 else (struct.unpack(">H", p[:2])[0] if len(p) >= 2 else 0)
    return PROTO.get(proto, f"0x{proto:04x}")

def main(argv):
    if argv[:1] == ["--self-test"]:
        body = b"\xff\x03\xc0\x21\x01\x01\x00\x04"
        fcs = fcs16(body) ^ 0xFFFF
        frame = body + bytes([fcs & 0xFF, fcs >> 8])
        esc = bytearray(b"\x7e")
        for b in frame: esc += bytes([0x7D, b ^ 0x20]) if b in (0x7E, 0x7D) or b < 0x20 else bytes([b])
        esc += b"\x7e"
        rec = b"\x07" + b"\0" * 4 + b"\x02" + struct.pack(">H", len(esc)) + bytes(esc)
        (t, d, data), = parse_record(rec); (f,) = frames(data)
        assert d == "rx" and fcs16(f) == 0xF0B8 and describe(f) == "LCP", (d, hex(fcs16(f)))
        print("self-test ok"); return 0
    buf = open(argv[0], "rb").read()
    nshow = int(argv[argv.index("--frames") + 1]) if "--frames" in argv else 12
    recs = parse_record(buf)
    for d in ("tx", "rx"):
        stream = b"".join(x for _, dd, x in recs if dd == d)
        fr = frames(stream); good = sum(fcs16(f) == 0xF0B8 for f in fr)
        print(f"{d}: {len(stream)} B raw, first bytes {stream[:16].hex(' ')}; {len(fr)} frames, FCS ok {good}, bad {len(fr)-good}")
        counts = {}
        for f in fr: counts[describe(f)] = counts.get(describe(f), 0) + 1
        print("   protocols:", counts)
        for f in fr[:nshow]: print(f"   {describe(f):9} {len(f):4} B  fcs={'ok' if fcs16(f) == 0xF0B8 else 'BAD'}  {f[:12].hex(' ')}")
    print("events:", [(round(t, 1), d) for t, d, _ in recs if d.endswith("eof")])
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

#!/usr/bin/python3 -I
"""Run IOS commands on a dynamips console (Phase 11.4): ios_con.py [HOST [PORT]] < commands, one per line.
Prints each command's output without its echo line. Default 10.0.2.15:5030 (R2; GNS3 consoles bind the VM's host
address, inside the VM only). Enters enable mode (no enable secret in the lab) and sets terminal length 0.
Self-test: ios_con.py --self-test"""
import re, socket, sys, time

PROMPT = re.compile(rb"\r?\n?[\w.-]+(\([\w-]+\))?[>#] ?$")

def strip_telnet(d, s):
    out, i = b"", 0
    while i < len(d):
        if d[i] == 255 and i + 2 < len(d) and d[i + 1] in (251, 252, 253, 254):
            if s: s.sendall(bytes([255, 254 if d[i + 1] in (251, 252) else 252, d[i + 2]]))
            i += 3
        else:
            out += d[i:i + 1]; i += 1
    return out

class Con:
    def __init__(self, host, port):
        self.s = socket.create_connection((host, port), 10); self.s.settimeout(2)
        self.s.sendall(b"\r"); self.read(30)
        self.cmd("enable"); self.cmd("terminal length 0")
    def read(self, secs):
        buf, end = b"", time.time() + secs
        while time.time() < end:
            try:
                d = self.s.recv(65536)
            except socket.timeout:
                if PROMPT.search(buf): return buf
                if not buf: self.s.sendall(b"\r")
                continue
            if not d: break
            buf += strip_telnet(d, self.s)
            if PROMPT.search(buf) and not buf.rstrip().endswith(b"--More--"): return buf
        return buf
    def cmd(self, c, secs=60):
        self.s.sendall(c.encode() + b"\r")
        out = self.read(secs).decode("latin-1").replace("\r", "").split("\n")
        return "\n".join(out[1:-1])   # drop the echo and the prompt

def self_test():
    assert PROMPT.search(b"\r\nR2#") and PROMPT.search(b"\nR2(config-router)#") and PROMPT.search(b"R2>")
    assert not PROMPT.search(b"Building configuration...")
    assert strip_telnet(b"\xff\xfb\x01ok", None) == b"ok"
    print("ios_con self-test ok")

if __name__ == "__main__":
    if "--self-test" in sys.argv:
        self_test(); sys.exit()
    host = sys.argv[1] if len(sys.argv) > 1 else "10.0.2.15"; port = int(sys.argv[2]) if len(sys.argv) > 2 else 5030
    c = Con(host, port)
    for line in sys.stdin.read().splitlines():
        if line.strip():
            print(c.cmd(line))
    c.cmd("end")

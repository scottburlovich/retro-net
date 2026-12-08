#!/usr/bin/python3 -I
"""Scripted BBS caller for Phase 7 (runs on the NAS, like the t4 clients): dials the BBS transport 10.0.2.15:5471
directly, signs up a new synthetic handle (random password, never stored), reads the sysop message, posts one,
downloads FOXTEST.TXT with ZMODEM (lrzsz `rz`) and says goodbye. Prints one JSON result line.
Usage: t7_bbs_client.py [--host 10.0.2.15] [--port 5471] [--hold SECS]   (--hold: connect, idle, hang up: T7-07)"""
import hashlib, json, os, re, secrets, socket, subprocess, sys, tempfile, time

def opt(n, d):
    return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d

class Call:
    def __init__(self, host, port):
        self.s = socket.create_connection((host, port), 10); self.s.settimeout(30); self.buf = b""
    def until_any(self, texts):
        """Read until the earliest of texts; returns everything seen up to and including it."""
        while True:
            hits = [(self.buf.find(t.encode()), t) for t in texts if t.encode() in self.buf]
            if hits:
                i, t = min(hits); i += len(t.encode())
                seen, self.buf = self.buf[:i], self.buf[i:]
                return seen.decode("cp437", "replace")
            d = self.s.recv(4096)
            if not d:
                raise EOFError(f"hung up waiting for {texts!r}; got {self.buf[-200:]!r}")
            self.buf += d
    def until(self, text):
        t = text.encode()
        while t not in self.buf:
            d = self.s.recv(4096)
            if not d:
                raise EOFError(f"hung up waiting for {text!r}; got {self.buf[-200:]!r}")
            self.buf += d
        i = self.buf.index(t) + len(t); seen, self.buf = self.buf[:i], self.buf[i:]
        return seen.decode("cp437", "replace")
    def send(self, text):
        self.s.sendall(text.encode())

def main():
    host, port = opt("--host", "10.0.2.15"), int(opt("--port", "5471"))
    t0 = time.time(); c = Call(host, port)
    if "--hold" in sys.argv:
        end, hung = t0 + float(opt("--hold", "10")), False
        while time.time() < end and not hung:  # stop as soon as the far end hangs up
            c.s.settimeout(max(0.1, end - time.time()))
            try:
                hung = c.s.recv(4096) == b""
            except socket.timeout:
                pass
        c.s.close(); print(json.dumps({"held": round(time.time() - t0, 1), "far_end_hung_up": hung})); return
    time.sleep(3)  # the BBS ignores input for its first 2 s (bytes from before CONNECT)
    handle, pw = "t7p" + secrets.token_hex(3), secrets.token_hex(8)
    r = {"handle": handle}
    c.send("\r"); c.until("(NEW to sign up): ")
    c.send("NEW\r"); c.until("3-20): "); c.send(handle + "\r")
    c.until("characters): "); c.send(pw + "\r"); c.until("Again: "); c.send(pw + "\r")
    r["welcome"] = f"Welcome, {handle}!" in c.until("[G]oodbye: ")
    c.send("M"); c.until("Q to quit: "); c.send("1")
    c.until("[Q]uit: "); c.send("R"); seen = ""
    while True:  # page through the board: [N]ext until the board prompt comes back
        seen += c.until_any(["[N]ext or [Q]uit:", "[P]ost  [Q]uit: "])
        if seen.endswith("[P]ost  [Q]uit: "):
            break
        c.send("N")
    r["read_sysop"] = "Welcome to RetroNet BBS" in seen
    subject = f"Hello from {handle}"
    c.send("P"); c.until("Subject: "); c.send(subject + "\r"); c.until(" 1: ")
    c.send("Testing the boards over a scripted line.\r"); c.until(" 2: "); c.send("/S\r")
    r["posted"] = "Message saved." in c.until("[Q]uit: ")
    c.send("Q"); c.until("[G]oodbye: ")
    c.send("F"); menu = c.until("Enter to quit: ")
    menu = re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", menu)  # ANSI colours off
    n = [l.split(")")[0].split()[-1] for l in menu.splitlines() if "FOXTEST.TXT" in l][0]
    c.send(n + "\r"); c.until("by itself).\r\n")
    d = tempfile.mkdtemp()
    c.s.settimeout(None)
    rz = subprocess.run(["rz", "-b", "-q"], stdin=c.s.fileno(), stdout=c.s.fileno(), cwd=d, timeout=300)
    c.s.settimeout(30)
    got = os.path.join(d, "FOXTEST.TXT")
    r["rz_rc"] = rz.returncode
    r["zmodem_sha256"] = hashlib.sha256(open(got, "rb").read()).hexdigest() if os.path.exists(got) else None
    r["transfer_msg"] = "Transfer complete." in c.until("[G]oodbye: ")
    c.send("G"); r["goodbye"] = "Goodbye!" in c.until("Goodbye!")
    try:
        r["hung_up"] = c.s.recv(100) == b""
    except OSError:
        r["hung_up"] = True
    r["secs"] = round(time.time() - t0, 1)
    print(json.dumps(r))

if __name__ == "__main__":
    main()

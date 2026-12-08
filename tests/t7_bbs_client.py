#!/usr/bin/python3 -I
"""Scripted BBS caller for Phase 7 (runs on the NAS, like the t4 clients): dials the BBS transport 10.0.2.15:5471
directly (retro-cdr -> retro-sbbs-line -> Synchronet), signs up a new synthetic alias (random password, never
stored), reads the sysop's welcome e-mail, posts to the Local sub-board, downloads FOXTEST.TXT with ZMODEM
(lrzsz `rz`) and logs off. Prints one JSON result line.
Usage: t7_bbs_client.py [--host 10.0.2.15] [--port 5471] [--hold SECS]   (--hold: connect, idle, hang up: T7-07)
       t7_bbs_client.py --explore KEYS...   sign up, then send each KEYS item (\\r etc. escapes) and print the screen"""
import hashlib, json, os, re, secrets, socket, subprocess, sys, tempfile, time

ANSI = re.compile(rb"\x1b\[[0-9;?]*[A-Za-z]")

def opt(n, d):
    return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d

class Call:
    def __init__(self, host, port):
        self.s = socket.create_connection((host, port), 10); self.s.settimeout(60); self.buf = b""
    def text(self):
        return ANSI.sub(b"", self.buf).decode("cp437", "replace")
    def until_any(self, prompts):
        """Read until one of prompts shows (ANSI ignored). Returns (prompt, screen text up to it); keeps the rest."""
        while True:
            t = self.text()
            hits = sorted((t.find(p), p) for p in prompts if p in t)
            if hits:
                self.buf = b""   # prompts end their screen: Synchronet waits for our reply before sending more
                return hits[0][1], t
            try:
                self.buf += self.recv(prompts, t)
            except socket.timeout:
                raise TimeoutError(f"no {prompts!r} in 60 s; screen ends {t[-400:]!r}") from None
    def recv(self, prompts=None, t=""):
        d = self.s.recv(4096)
        if not d:
            raise EOFError(f"hung up waiting for {prompts!r}; got {t[-300:]!r}")
        if b"\x1b[6n" in d:   # ANSI probe (cursor position): answer like HyperTerminal, so Synchronet sees ANSI
            self.s.sendall(b"\x1b[24;80R")
        return d
    def until(self, prompt):
        return self.until_any([prompt])[1]
    def send(self, text):
        self.s.sendall(text.encode("latin-1"))
    def screen(self, secs):
        end = time.time() + secs
        while time.time() < end:
            self.s.settimeout(max(0.1, end - time.time()))
            try:
                self.buf += self.recv()
            except socket.timeout:
                continue
            except EOFError:
                break
        self.s.settimeout(60); t = self.text(); self.buf = b""
        return t

def signup_replies(alias, pw, real):
    """Synchronet 3.21 new-user flow (questions set by sbbs-setup), ANSI terminal: prompt -> reply, up to the main
    menu ("Notices: "). Shared with the Win98 test (tests/t7_guest.py)."""
    return {
        "Login: ": "New\r",
        "automatic terminal type detection?": "\r",          # Yes
        "BACKSPACE or DELETE-LEFT key: ": "\x08",
        "terminal support mouse reporting?": "N",            # asked of ANSI terminals
        "IBM extended ASCII (CP437)?": "Y",
        "Enter your full name or alias: ": alias + "\r",
        "Enter your full real name: ": real + "\r",          # unique: a duplicate gets restriction O
        "Enter your location (e.g. city, state): ": "Lab City\r",
        "Is the above information correct?": "\r",           # Yes
        "[Hit a key]": "\r",
        "Enter a different password?": "\r",                 # Yes: choose our own
        "New password (4-40 characters): ": pw + "\r",
        "Enter this password for verification: ": pw + "\r",
        "Where did you hear about this BBS?": "Phase 7 test\r",
        "Enter number of bulletin or [": "Q",
        "Read your unread mail now?": "\r",                  # Yes: the sysop's welcome
        "(1 of 1): ": "\r",                                  # plain-text mail reader: next (the end)
        "Quit or [View] ?": "Q",                             # ANSI list reader (msglist): quit
        "Search all groups for new messages?": "N",
    }

def sign_up(c, alias, pw, r):
    replies = signup_replies(alias, pw, f"T7 Caller {alias[3:]}")
    for _ in range(40):   # the flow has ~25 prompts; more means a loop
        p, t = c.until_any(list(replies) + ["Notices: "])
        if "--trace" in sys.argv:
            print(f"{p!r} -> {replies.get(p)!r}", file=sys.stderr)
        if "NightOwl welcomes you to RetroNet BBS!" in t:
            r["read_welcome"] = True
        if p == "Notices: ":
            return t
        c.send(replies[p])
    raise RuntimeError(f"sign-up loops; last prompt {p!r}, screen ends {t[-400:]!r}")

def main():
    host, port = opt("--host", "10.0.2.15"), int(opt("--port", "5471"))
    t0 = time.time(); c = Call(host, port)
    if "--hold" in sys.argv:
        time.sleep(3); c.send("\r")   # past the line's 2 s drain: it connects to Synchronet
        end, hung = t0 + float(opt("--hold", "10")), False
        while time.time() < end and not hung:  # stop as soon as the far end hangs up
            c.s.settimeout(max(0.1, end - time.time()))
            try:
                hung = c.s.recv(4096) == b""
            except socket.timeout:
                pass
        c.s.close(); print(json.dumps({"held": round(time.time() - t0, 1), "far_end_hung_up": hung})); return
    time.sleep(3)  # the line ignores input for its first 2 s (bytes from before CONNECT), then waits for Enter
    alias, pw = "t7s" + secrets.token_hex(3), secrets.token_hex(6)
    r = {"alias": alias, "read_welcome": False}
    c.send("\r")
    r["main_menu"] = "Logoff BBS" in sign_up(c, alias, pw, r)
    if "--explore" in sys.argv:
        for k in sys.argv[sys.argv.index("--explore") + 1:]:
            c.send(k.encode().decode("unicode_escape")); print(c.screen(4)[-1500:].replace("\r", "")); print("=====")
        return
    c.send("2"); c.until("[2] General: ")    # sub 1 (Sysop Notices) is read-only
    subject = f"Hello from {alias}"
    c.send("P"); c.until("Subject: "); c.send(subject + "\r"); c.until("FSEditor")   # ANSI callers get FSEditor
    c.send("Testing the boards over a scripted line.\r\x1a")                     # Ctrl-Z: save
    p, t = c.until_any(["[Hit a key]", "[2] General: "])
    r["posted"] = "Posted on Local General" in t
    if p == "[Hit a key]":
        c.send("\r"); c.until("[2] General: ")
    c.send("T"); c.until(": "); c.send("D"); c.until("Filespec [All Files]: "); c.send("FOXTEST.TXT\r")
    r["listed_24480"] = "24,480" in c.until("Protocol, ")
    c.send("Z"); c.until("Hang up after transfer"); c.send("N"); time.sleep(1)
    d = tempfile.mkdtemp()
    c.s.settimeout(None)
    rz = subprocess.run(["rz", "-b", "-q"], stdin=c.s.fileno(), stdout=c.s.fileno(), cwd=d, timeout=300)
    c.s.settimeout(60)
    got = os.path.join(d, "FOXTEST.TXT")
    r["rz_rc"] = rz.returncode
    r["zmodem_sha256"] = hashlib.sha256(open(got, "rb").read()).hexdigest() if os.path.exists(got) else None
    while True:  # back to the file section prompt, past any [Hit a key]
        p, t = c.until_any(["[Hit a key]", "Text Files: ", "BBS Related: "])
        if p != "[Hit a key]":
            break
        c.send("\r")
    c.send("O")
    while True:
        p, t = c.until_any(["Log off", "another fine Synchronet BBS", "[Hit a key]"])  # text/logoff.msg
        if p != "Log off" and p != "[Hit a key]":
            break
        c.send("Y" if p == "Log off" else "\r")
    r["goodbye"] = True
    try:
        c.s.settimeout(30); hung = False
        while not hung:
            hung = c.s.recv(4096) == b""
        r["hung_up"] = True
    except OSError:
        r["hung_up"] = False
    r["secs"] = round(time.time() - t0, 1)
    print(json.dumps(r))

if __name__ == "__main__":
    main()

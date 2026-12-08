#!/usr/bin/env python3
"""Phase 7 tests in Win98 (T7-01, T7-02, T7-03, T7-04) on a subscriber machine, under the fail-closed launcher.
Usage: t7_guest.py [--dry-run] <machine-dir> <evidence-dir> [steps]   steps: busy,full,ppp,bbs (default all, in order)
  busy  HyperTerminal dials 5550199: the modem reports BUSY (screenshot), CDR outcome busy
  full  4 scripted calls hold every ISP1 line, DUN dials RetroNet (5550142): error 676 (screenshot), CDR busy
  ppp   DUN dials RetroNet with the saved password: CHAP, address, CDR connected; hung up with retro-kick
  bbs   HyperTerminal dials 5550171 (Synchronet): sign up, read the welcome mail, post, ZMODEM download of
        FOXTEST.TXT, log off; no pppd
Judged from host and NAS evidence (screenshots, sbbs/retro-cdr journal, COM1 listing). The BBS alias and
password are generated per run and never stored."""
import json, os, secrets, subprocess, sys, threading, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools", "auto86"))
import guest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from t7_bbs_client import signup_replies

REPO = guest.REPO
SSH = ["ssh", "-F", f"{REPO}/local/ssh_config", "-o", "BatchMode=yes", "retrolab"]

def nas(cmd, **kw):
    return subprocess.run(SSH + [cmd], capture_output=True, text=True, **kw).stdout

def cdrs(since):
    out = nas(f"sudo journalctl -t retro-cdr --since '{since}' --no-pager -o cat")
    return [json.loads(l) for l in out.splitlines() if l.startswith("{")]

class Spy:
    """Node 1's screen, read from Synchronet's spy socket on the NAS (tests/sbbs_spy.py; read-only)."""
    def __init__(self):
        nas("sudo pkill -f '^python3 -I /tmp/sbbs_spy.py' || true")   # one reader per node; an idle one outlives ssh
        self.p = subprocess.Popen(SSH + ["sudo python3 -I /tmp/sbbs_spy.py 1200"], stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace")
        self.buf, self.all = "", ""
        threading.Thread(target=self.read, daemon=True).start()
    def read(self):
        for ch in iter(lambda: self.p.stdout.read(1), ""):
            self.buf += ch; self.all += ch
    def expect(self, g, prompts, secs=90):
        """Run the guest until one of prompts is on node 1's screen; returns (prompt, screen since the last one)."""
        prompts = [prompts] if isinstance(prompts, str) else prompts
        for _ in range(secs):
            hits = sorted((self.buf.find(p), p) for p in prompts if p in self.buf)
            if hits:
                seen, self.buf = self.buf, ""
                g.hold(1)   # let the prompt finish drawing before typing
                return hits[0][1], seen
            g.hold(1)
        raise TimeoutError(f"no {prompts!r} on node 1 in {secs} s; screen ends {self.buf[-300:]!r}")
    def close(self):
        self.p.terminate(); nas("sudo pkill -f '^python3 -I /tmp/sbbs_spy.py' || true")

class Run:
    def __init__(self, g, ev):
        self.g, self.ev, self.res = g, ev, {}
    def keys(self, text, ms=300):
        self.g.a.type(text.replace("\r", "\n")); self.g.a.cmd(f"step {ms}")  # the Enter key; HyperTerminal sends CR
    def hyperterminal(self, name, number):
        """New HyperTerminal connection to number; returns once Dial was pressed."""
        g = self.g
        g.run("HYPERTRM"); g.hold(6); g.shot(f"ht-{name}-new")
        self.keys(name + "\n", 1500); g.hold(2); g.shot(f"ht-{name}-connect-to")   # name; default icon
        self.keys(number + "\n", 1500); g.hold(2); g.shot(f"ht-{name}-dial")       # phone number (other fields default)
        self.keys("\n")                                                             # Dial
    def ht_close(self, name):
        g = self.g
        g.a.press("alt", "f4"); g.hold(2); g.shot(f"ht-{name}-close")
        self.keys("n", 500); g.hold(2)    # "save session?" no (the far end has hung up by now)

    def busy(self):
        t0 = time.strftime("%F %T"); g = self.g
        self.hyperterminal("busy", "5550199"); g.hold(25); g.shot("T7-02-busy")
        g.a.press("esc"); g.hold(2); self.ht_close("busy")
        r = [c for c in cdrs(t0) if c["number"] == "5550199"]
        self.res["T7-02"] = {"cdr": r, "pass_cdr": bool(r) and all(c["outcome"] == "busy" for c in r),
                             "judge": "T7-02-busy.png must show Busy"}

    def full(self):
        t0 = time.strftime("%F %T"); g = self.g
        hold = nas("sudo sh -c 'T4_LIB=1; . /tmp/t4_lines.sh; for i in 1 2 3 4; do client_up $i \"\" </dev/null >/dev/null 2>&1; done; "
                   "for i in 1 2 3 4; do wait_ip $i 90; done; leases_held'")
        g.run("RUNDLL32 RNAUI.DLL,RnaDial RetroNet"); g.hold(4); g.shot("T7-03-dial")
        self.keys("\n"); g.hold(30); g.shot("T7-03-676")
        g.a.press("esc"); g.hold(2); g.a.press("esc"); g.hold(2)   # close the error box (Enter would hit More Help)
        nas("sudo sh -c 'T4_LIB=1; . /tmp/t4_lines.sh; cleanup </dev/null >/dev/null 2>&1'")
        r = [c for c in cdrs(t0) if c["number"] == "5550142" and c["user"] is None]
        self.res["T7-03"] = {"lines_held": hold.split(), "cdr": r, "pass_cdr": bool(r) and r[0]["outcome"] == "busy",
                             "judge": "T7-03-676.png must show error 676 / the line is busy"}

    def ppp(self):
        t0 = time.strftime("%F %T"); g = self.g
        g.run("RUNDLL32 RNAUI.DLL,RnaDial RetroNet"); g.hold(4)
        self.keys("\n"); g.hold(50); g.shot("T7-01-ppp-connected")
        lease = nas("sudo retro-stat leases")
        nas("sudo retro-kick dialtest"); g.hold(8); g.shot("T7-01-ppp-hungup")
        g.a.press("esc"); g.hold(2)   # never Enter here: a "reconnect?" box would dial again
        r = [c for c in cdrs(t0) if c["number"] == "5550142"]
        self.res["T7-01-ppp"] = {"leases": lease.strip(), "cdr": r,
                                 "pass": bool(r) and r[-1]["outcome"] == "connected" and r[-1]["user"] == "dialtest"}

    def bbs(self):
        """Synchronet over HyperTerminal: the same prompts as tests/t7_bbs_client.py. Each key is typed once node 1's
        screen (spy socket) shows the prompt it answers."""
        t0 = time.strftime("%F %T"); g = self.g
        alias, pw = "w98" + secrets.token_hex(3), secrets.token_hex(5)
        replies = signup_replies(alias, pw, f"Win98 Caller {alias[3:]}")
        g.run('COMMAND /C DEL C:\\WINDOWS\\DESKTOP\\FOXTEST.TXT'); g.hold(8)   # HyperTerminal skips a file it already has
        spy = Spy(); self.spy = spy
        self.hyperterminal("bbs", "5550171"); g.hold(35)
        g.a.press("alt", "space"); g.a.cmd("step 500"); self.keys("x"); g.hold(2); g.shot("T7-04-1-connected")
        self.keys("\r")
        shots = {"Login: ": "T7-04-2-login", "Enter your full name or alias: ": "T7-04-2b-terminal",
                 "Enter a different password?": "T7-04-3-password", "Quit or [View] ?": "T7-04-4-read-welcome"}
        for _ in range(40):
            p, _seen = spy.expect(g, list(replies) + ["Notices: "])
            if p in shots:
                g.shot(shots.pop(p))
            if p == "Notices: ":
                break
            if replies[p] == "\x08":
                g.a.press("bksp"); g.a.cmd("step 300")
            else:
                self.keys(replies[p])
        g.shot("T7-04-5-main")
        self.keys("2"); spy.expect(g, "[2] General: ")                      # sub 1 is read-only
        self.keys("P"); spy.expect(g, "Subject: ")
        self.keys(f"Hi from Win98 {alias}\r"); spy.expect(g, "FSEditor")
        self.keys("Posted from HyperTerminal over a 33.6k modem.\r"); g.hold(2)
        g.a.press("ctrl", "z"); g.a.cmd("step 300")                         # Ctrl-Z saves
        p, _ = spy.expect(g, ["[Hit a key]", "[2] General: "]); g.shot("T7-04-6-posted")
        if p == "[Hit a key]":
            self.keys("\r"); spy.expect(g, "[2] General: ")
        self.keys("T"); spy.expect(g, "BBS Related: ")
        self.keys("D"); spy.expect(g, "Filespec [All Files]: ")
        self.keys("FOXTEST.TXT\r"); spy.expect(g, "Protocol, "); g.shot("T7-04-7-file")
        self.keys("Z"); spy.expect(g, "Hang up after transfer")
        self.keys("N")                                                       # HyperTerminal auto-starts ZMODEM receive
        g.hold(15); g.shot("T7-04-8-zmodem")
        while True:
            p, _ = spy.expect(g, ["[Hit a key]", "Text Files: ", "BBS Related: "], 180)
            if p != "[Hit a key]":
                break
            self.keys("\r")
        g.shot("T7-04-9-after-transfer")
        pppd_during = nas("pgrep -c -f '^/usr/sbin/pppd call retro-line' || true").strip()
        self.keys("O")
        while True:
            p, _ = spy.expect(g, ["Log off", "[Hit a key]", "another fine Synchronet BBS"])
            if p == "another fine Synchronet BBS":
                break
            self.keys("Y" if p == "Log off" else "\r")
        g.hold(8); g.shot("T7-04-10-goodbye"); spy.close()
        open(f"{self.ev}/T7-04-node1-screen.txt", "w").write(spy.all)
        self.ht_close("bbs")
        g.run('COMMAND /C DIR /S C:\\FOXTEST.TXT > COM1'); g.hold(25)
        listing = g.com1().decode("ascii", "replace")
        open(f"{self.ev}/T7-04-dir.txt", "w").write(listing)
        log = nas(f"sudo journalctl -u sbbs --since '{t0}' --no-pager -o cat")
        open(f"{self.ev}/T7-04-sbbs-journal.txt", "w").write(log)
        lease_lines = nas(f"sudo journalctl -t retro-lease --since '{t0}' --no-pager -o cat")
        r = [c for c in cdrs(t0) if c["number"] == "5550171"]
        a = alias.capitalize()   # Synchronet capitalises the alias
        ok = all(s in log for s in (f"New user: {a}", f"<{a}> posted to All on Local General",
                                     f"<{a}> downloaded FOXTEST.TXT (24480 bytes)")) \
             and any(f"<{a}>" in l and " Logon " in l for l in log.splitlines())
        self.res["T7-04"] = {"alias": a, "sbbs_log_ok": ok, "cdr": r, "pppd_during": pppd_during,
                             "retro_lease_lines_during": lease_lines.strip(), "guest_dir_has_24480": "24,480" in listing,
                             "pass": ok and bool(r) and r[-1]["outcome"] == "connected" and r[-1]["user"] == a
                                     and pppd_during == "0" and not lease_lines.strip() and "24,480" in listing}

def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) not in (2, 3):
        sys.exit(__doc__)
    m, ev = os.path.abspath(args[0]), os.path.abspath(args[1])
    steps = (args[2] if len(args) == 3 else "busy,full,ppp,bbs").split(",")
    print(f"machine {m}; evidence {ev}; steps {steps}")
    if "--dry-run" in sys.argv:
        return
    subprocess.run(["scp", "-F", f"{REPO}/local/ssh_config", "-q", f"{REPO}/tests/t4_lines.sh", f"{REPO}/tests/sbbs_spy.py", "retrolab:/tmp/"], check=True)
    g = guest.Guest.launch(m, ev, copied="--copied" in sys.argv)
    r = Run(g, ev)
    try:
        g.boot(90000)
        g.a.cmd("ff off")
        g.a.press("esc"); g.a.cmd("step 1500")  # Welcome to Windows 98
        for s in steps:
            getattr(r, s)()
            json.dump(r.res, open(f"{ev}/RESULTS.json", "w"), indent=1)
        g.shutdown()
    except BaseException:
        json.dump(r.res, open(f"{ev}/RESULTS.json", "w"), indent=1)
        g.close(); raise
    print(json.dumps(r.res, indent=1))

if __name__ == "__main__":
    main()

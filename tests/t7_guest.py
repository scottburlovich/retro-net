#!/usr/bin/env python3
"""Phase 7 tests in Win98 (T7-01, T7-02, T7-03, T7-04) on a subscriber machine, under the fail-closed launcher.
Usage: t7_guest.py [--dry-run] <machine-dir> <evidence-dir> [steps]   steps: busy,full,ppp,bbs (default all, in order)
  busy  HyperTerminal dials 5550199: the modem reports BUSY (screenshot), CDR outcome busy
  full  4 scripted calls hold every ISP1 line, DUN dials RetroNet (5550142): error 676 (screenshot), CDR busy
  ppp   DUN dials RetroNet with the saved password: CHAP, address, CDR connected; hung up with retro-kick
  bbs   HyperTerminal dials 5550171: sign up, read, post, ZMODEM download of FOXTEST.TXT, goodbye; no pppd
Judged from host and NAS evidence (screenshots, retro-bbs/retro-cdr journal, COM1 listing). The BBS handle and
password are generated per run and never stored."""
import json, os, secrets, subprocess, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools", "auto86"))
import guest

REPO = guest.REPO
SSH = ["ssh", "-F", f"{REPO}/local/ssh_config", "-o", "BatchMode=yes", "retrolab"]

def nas(cmd, **kw):
    return subprocess.run(SSH + [cmd], capture_output=True, text=True, **kw).stdout

def cdrs(since):
    out = nas(f"sudo journalctl -t retro-cdr --since '{since}' --no-pager -o cat")
    return [json.loads(l) for l in out.splitlines() if l.startswith("{")]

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
        t0 = time.strftime("%F %T"); g = self.g
        handle, pw = "w98" + secrets.token_hex(3), secrets.token_hex(5)
        lease_log0 = nas("sudo journalctl -t retro-lease --since '-1 s' --no-pager -o cat | wc -l")
        self.hyperterminal("bbs", "5550171"); g.hold(35)
        g.a.press("alt", "space"); g.a.cmd("step 500"); self.keys("x"); g.hold(2); g.shot("T7-04-1-connected")
        self.keys("\r"); g.hold(4); g.shot("T7-04-2-banner")
        for text, secs in (("NEW\r", 3), (handle + "\r", 3), (pw + "\r", 3), (pw + "\r", 4)):
            self.keys(text); g.hold(secs)
        g.shot("T7-04-3-welcome")
        self.keys("M"); g.hold(3); self.keys("1"); g.hold(3); self.keys("R"); g.hold(5); g.shot("T7-04-4-read")
        for _ in range(12):  # page to the end of the board
            self.keys("N"); g.hold(2)
        self.keys("P"); g.hold(3); self.keys(f"Hi from Win98 {handle}\r"); g.hold(3)
        self.keys("Posted from HyperTerminal over a 33.6k modem.\r"); g.hold(3); self.keys("/S\r"); g.hold(4)
        g.shot("T7-04-5-posted")
        self.keys("Q"); g.hold(3); self.keys("F"); g.hold(4); g.shot("T7-04-6-files")
        self.keys("1\r"); g.hold(45); g.shot("T7-04-7-zmodem")
        g.hold(10); g.shot("T7-04-8-after-transfer")
        pppd_during = nas("pgrep -c -f '^/usr/sbin/pppd call retro-line' || true").strip()
        self.keys("G"); g.hold(8); g.shot("T7-04-9-goodbye")
        self.ht_close("bbs")
        g.run('COMMAND /C DIR /S C:\\FOXTEST.TXT > COM1'); g.hold(25)
        listing = g.com1().decode("ascii", "replace")
        open(f"{self.ev}/T7-04-dir.txt", "w").write(listing)
        log = nas(f"sudo journalctl -t retro-bbs --since '{t0}' --no-pager -o cat")
        open(f"{self.ev}/T7-04-bbs-journal.txt", "w").write(log)
        lease_lines = nas(f"sudo journalctl -t retro-lease --since '{t0}' --no-pager -o cat")
        r = [c for c in cdrs(t0) if c["number"] == "5550171"]
        ok = all(s in log for s in (f"new user {handle}", f"login {handle}", f"{handle} posted to General",
                                     f"{handle} download FOXTEST.TXT ok", f"logoff {handle}"))
        self.res["T7-04"] = {"handle": handle, "bbs_log_ok": ok, "cdr": r, "pppd_during": pppd_during,
                             "retro_lease_lines_during": lease_lines.strip(), "guest_dir_has_24480": "24,480" in listing,
                             "pass": ok and bool(r) and r[-1]["outcome"] == "connected" and r[-1]["user"] == handle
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
    subprocess.run(["scp", "-F", f"{REPO}/local/ssh_config", "-q", f"{REPO}/tests/t4_lines.sh", "retrolab:/tmp/"], check=True)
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

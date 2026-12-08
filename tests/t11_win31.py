#!/usr/bin/env python3
"""T11-5 (Win 3.1): the Windows 3.1 + Trumpet Winsock 3.0 subscriber dials ISP1 and uses the Internet (Phase 11.5).
Usage: t11_win31.py <machine-dir> <evidence-dir> [--user dialtest2]   (retrolab VM running, topology up)
  Runs the machine (fail-closed launcher, automation socket), DIAL.BAT starts Windows with Trumpet's automatic login.
  Checks: T11-5a NAS authenticates the user with CHAP and assigns an address; T11-5b the NAS pings the guest;
  T11-5c Trumpet Ping in the guest resolves www.retronet.test through the lab DNS and its echo requests reach
  10.65.0.80 (tcpdump on the NAS's ppp interface); T11-5d Dialler > Bye hangs up and retro-cdr writes a
  "connected" record for the user. Evidence: t11-win31.log and screenshots in <evidence-dir>."""
import json, os, re, subprocess, sys, threading, time
REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(REPO, "tools", "auto86"))
import guest

SSH = ["ssh", "-F", f"{REPO}/local/ssh_config", "-o", "BatchMode=yes", "retrolab"]

def nas(cmd, timeout=60):
    return subprocess.run(SSH + [cmd], capture_output=True, text=True, timeout=timeout).stdout

class Clock(threading.Thread):
    """Keeps a held machine running in real time (modem, pppd and TCP timers are wall-clock) while the test
    talks to the NAS; key presses take the lock so they land between steps."""
    def __init__(self, a):
        super().__init__(daemon=True); self.a, self.lock, self.on = a, threading.Lock(), True
    def run(self):
        while self.on:
            with self.lock:
                self.a.cmd("step 200 paced")
    def do(self, fn, *args):
        with self.lock:
            return fn(*args)

def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    user = sys.argv[sys.argv.index("--user") + 1] if "--user" in sys.argv else "dialtest2"
    if user in args:
        args.remove(user)
    if len(args) != 2:
        sys.exit(__doc__)
    m, ev = os.path.abspath(args[0]), os.path.abspath(args[1])
    os.makedirs(ev, exist_ok=True)
    out = open(f"{ev}/t11-win31.log", "a")
    fails = []
    def say(s):
        print(s); out.write(s + "\n"); out.flush()
    def check(name, ok, detail=""):
        say(f"  {'ok' if ok else 'FAIL'}: {name}" + (f" ({detail})" if detail else ""))
        if not ok:
            fails.append(name)
    say(f"T11-5 Win 3.1 {time.strftime('%F %T')} machine {m} user {user}")
    auth0 = int(nas(f"sudo -n grep -c 'Peer {user} authenticated' /var/log/retro-isp/ppp-line1.log").strip() or 0)
    cdr0 = int(nas("sudo -n wc -l < /var/log/retro-isp/cdr.log").strip() or 0)

    g = guest.Guest.launch(m, ev)
    a = g.a
    clock = None
    try:
        a.cmd("ff on")
        if not a.wait_text("C:\\>", 120000):
            raise SystemExit("no DOS prompt")
        a.cmd("ff off")
        a.type("DIAL\n")
        clock = Clock(a); clock.start()
        time.sleep(30); clock.do(g.shot, "t11-5-notice")
        clock.do(a.type, "\n")                                      # Trumpet's "demonstration has expired" notice
        ip = iface = None
        for _ in range(90):                                         # dial, CONNECT, LCP, CHAP, IPCP: up to 3 min
            time.sleep(2)
            log = nas("sudo -n tail -40 /var/log/retro-isp/ppp-line1.log")
            n = int(nas(f"sudo -n grep -c 'Peer {user} authenticated' /var/log/retro-isp/ppp-line1.log").strip() or 0)
            r = re.findall(r"remote IP address (\S+)", log); f = re.findall(r"Using interface (ppp\d+)", log)
            if n > auth0 and r and f and log.rfind("remote IP address") > log.rfind(f"Peer {user} authenticated"):
                ip, iface = r[-1], f[-1]; break
        clock.do(g.shot, "t11-5-online")
        check("T11-5a CHAP login and address", ip is not None, f"{user} -> {ip} on {iface}")
        if ip is None:
            raise SystemExit(1)
        # Once online, Trumpet opens its licence-terms dialog (registration procedure; modal, mouse only). Press its
        # Cancel - never Accept - at about (187, 297): pointer to the top-left corner first (clamps at 0,0), then move in
        # 4-mickey steps (Windows 3.1 doubles them past its threshold: about 1.8 px per mickey here).
        time.sleep(8)
        def cancel_licence():
            for _ in range(60):
                a.cmd("mouse -10 -10 0"); a.cmd("step 20 paced")
            for _ in range(26):
                a.cmd("mouse 4 0 0"); a.cmd("step 20 paced")
            for _ in range(41):
                a.cmd("mouse 0 4 0"); a.cmd("step 20 paced")
            a.cmd("step 300 paced"); g.shot("t11-5-licence")
            a.cmd("mouse 0 0 1"); a.cmd("step 150 paced"); a.cmd("mouse 0 0 0"); a.cmd("step 1500 paced")
            g.shot("t11-5-licence-cancelled")
        clock.do(cancel_licence)
        p = nas(f"ping -c 5 -W 4 {ip} | tail -2")
        got = re.search(r"(\d+) received", p)
        check("T11-5b NAS pings the guest", bool(got) and int(got.group(1)) >= 4, p.strip().replace("\n", "; "))

        def keys(*seq):                                              # (press, chord...) or ("type", text) or ("ms", n)
            for k in seq:
                if k[0] == "type":
                    a.type(k[1])
                elif k[0] == "ms":
                    a.cmd(f"step {k[1]} paced")
                else:
                    a.press(*k)
        cap = subprocess.Popen(SSH + [f"sudo -n timeout 40 tcpdump -lni {iface} -c 6 "
                                      f"'src {ip} and (icmp or udp port 53)' 2>/dev/null"], stdout=subprocess.PIPE, text=True)
        time.sleep(2)
        clock.do(keys, ("alt", "tab"), ("ms", 1500), ("alt", "f"), ("ms", 600), ("type", "r"), ("ms", 1000),
                 ("type", "C:\\TRUMPET\\TRUMPING.EXE www.retronet.test\n"), ("ms", 6000), ("type", "\n"))
        dump = cap.communicate(timeout=60)[0]
        clock.do(g.shot, "t11-5-ping")
        say("    | " + dump.strip().replace("\n", "\n    | "))
        dns = re.search(r"> 10\.65\.0\.53\.53: .*A\? www\.retronet\.test", dump)
        echo = len(re.findall(r"> 10\.65\.0\.80: ICMP echo request", dump))
        check("T11-5c guest resolves www.retronet.test and pings it", bool(dns) and echo >= 3, f"DNS query {bool(dns)}, {echo} echo requests")

        # back to Trumpet's window (two Alt+Tabs with Alt held: Ping -> Program Manager -> Trumpet), Dialler > Bye
        def to_trumpet():
            a.cmd("key down 56"); a.cmd("key down 15"); a.cmd("key up 15"); a.cmd("step 200 paced")
            a.cmd("key down 15"); a.cmd("key up 15"); a.cmd("key up 56")
        clock.do(to_trumpet); time.sleep(2)
        clock.do(keys, ("alt", "d"), ("ms", 800), ("type", "b"))
        rec = None
        for _ in range(30):
            time.sleep(2)
            lines = nas(f"sudo -n tail -n +{cdr0 + 1} /var/log/retro-isp/cdr.log").splitlines()
            recs = [json.loads(l) for l in lines if l.startswith("{")]
            recs = [r for r in recs if r.get("user") == user]
            if recs:
                rec = recs[-1]; break
        clock.do(g.shot, "t11-5-bye")
        tail = nas("sudo -n tail -12 /var/log/retro-isp/ppp-line1.log")
        check("T11-5d hang-up and CDR record", bool(rec) and rec.get("outcome") == "connected",
              json.dumps(rec) if rec else "no CDR line")
        say("    | " + "\n    | ".join(l for l in tail.splitlines() if "Terminat" in l or "hangup" in l or "Connect time" in l))
    finally:
        if clock:
            clock.on = False; clock.join(5)
        g.close()
    say(f"T11-5 Win 3.1: {'passed' if not fails else 'FAILED: ' + ', '.join(fails)}")
    sys.exit(1 if fails else 0)

if __name__ == "__main__":
    main()

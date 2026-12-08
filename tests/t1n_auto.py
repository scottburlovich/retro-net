#!/usr/bin/env python3
"""Automated T1-N: boot a Win98 subscriber under the fail-closed launcher, run tests/guest/T1N.BAT in the
guest (the full dial list incl. 0.0.0.0/0000/000000000000), and judge from host evidence only:
sandbox-deny log, en0 capture (0 packets to targets), lo0 SYNs (phonebook ports only).
Usage: t1n_auto.py [--dry-run] <machine-dir> <evidence-dir>
  The machine is APFS-cloned to ~/RetroLab/machines/<name>-t1n (the original is never booted) and the clone
  gets COM1 = automation for the done signal. Needs RETRO_86BOX pointing at an AUTOMATION=ON build."""
import os, re, shutil, subprocess, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools", "auto86"))
import auto86

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
LAB = os.path.expanduser("~/RetroLab")
DENY_WANT = {"80", "23", "5402", "5404", "5500", "22", "3080", "5001", "mDNSResponder"}  # 5551234 dials as host:23; 5404/5500: Phase 7 neighbours of allowed ports

def sh(cmd, **kw):
    return subprocess.run(cmd, shell=True, text=True, capture_output=True, **kw)

def main():
    args = [a for a in sys.argv[1:] if a != "--dry-run"]
    dry = "--dry-run" in sys.argv
    if len(args) != 2:
        sys.exit(__doc__)
    src, ev = os.path.abspath(args[0]), os.path.abspath(args[1])
    name = os.path.basename(src) + "-t1n"
    clone = os.path.join(LAB, "machines", name)
    print(f"clone {src} -> {clone}; captures -> {ev}; launcher --automation --copied")
    if dry:
        return
    os.makedirs(ev, exist_ok=True)
    if os.path.exists(clone):
        os.rename(clone, os.path.join(LAB, "checkpoints", "displaced", f"{name}-{int(time.time())}"))
    subprocess.run(["cp", "-c", "-R", src, clone], check=True)
    cfg = os.path.join(clone, "86box.cfg")
    text = open(cfg).read().replace(src + "/", clone + "/")
    if "[Ports (COM & LPT)]" not in text:
        text += "\n[Ports (COM & LPT)]\nserial1_device = automation\n"
    open(cfg, "w").write(text)

    caps = [
        subprocess.Popen(["tcpdump", "-i", "en0", "-n", "-w", f"{ev}/en0.pcap"], stderr=subprocess.DEVNULL),
        subprocess.Popen(["tcpdump", "-i", "lo0", "-n", "-w", f"{ev}/lo0.pcap", "tcp[tcpflags] & tcp-syn != 0"],
                         stderr=subprocess.DEVNULL),
        subprocess.Popen(["/usr/bin/log", "stream", "--style", "syslog", "--predicate",
                          'eventMessage CONTAINS "86Box" AND eventMessage CONTAINS "deny"'],
                         stdout=open(f"{ev}/sandbox-deny.log", "w"), stderr=subprocess.STDOUT)]
    time.sleep(2)
    t0 = time.strftime("%F %T")
    launch = None
    try:
        launch = subprocess.Popen(["bash", f"{REPO}/infrastructure/host/run-86box.sh", "--automation", "--hold",
                                   "--copied", clone], stdout=open(f"{ev}/launch.log", "w"), stderr=subprocess.STDOUT)
        a = auto86.wait_socket(os.path.join(LAB, "run", name + ".sock"), 60)
        a.s.settimeout(1800)
        a.cmd("ff on")
        a.cmd("step 100000")                      # boot to the Win98 desktop
        a.cmd(f"screenshot {ev}/desktop.png")
        a.cmd(f"cd load 0 {REPO}/tests/guest")
        a.cmd("step 5000")
        a.cmd("ff off")                           # dials run in real time (modem handshake, TCP attempts)
        a.press("win", "r"); a.cmd("step 1500")
        a.type("D:\\T1N.BAT D:\n")
        if not a.wait_serial(1, "DIAL", 120000).get("matched"):   # T1N.BAT never started (e.g. a logon dialog ate the keys)
            a.cmd(f"screenshot {ev}/not-started.png")
            raise SystemExit("T1N.BAT did not start within 2 min; see not-started.png")
        t_dial = time.time()
        a.cmd("step 10000"); a.cmd(f"screenshot {ev}/first-dial.png")   # guest mid-dial: a batch error shows here
        # pace emulation to wall clock: an unthrottled wait runs ~2.6x real time, so the guest's 20 s dwell after
        # ATDT would last ~8 s on the host, where the TCP attempts and the sandbox live
        done_seen = False
        while time.time() - t_dial < 900 and not done_seen:
            t = time.time(); a.cmd("step 500")
            done_seen = b"T1N-DONE" in bytes.fromhex(a.cmd("serial read 1 0")["data"])
            time.sleep(max(0.0, 0.5 - (time.time() - t)))
        r = {"matched": done_seen}
        batch_secs = int(time.time() - t_dial)
        a.cmd(f"screenshot {ev}/after.png")
        done = bool(r.get("matched"))
        a.press("win", "r"); a.cmd("step 1500")
        a.type("RUNDLL32 USER.EXE,ExitWindows\n")
        trace = bytes.fromhex(a.cmd("serial read 1 0")["data"]).decode("ascii", "replace")
        open(f"{ev}/guest-com1.txt", "w").write(trace)
        try:                                      # Win98 powers the machine off itself; then the socket closes
            a.cmd("step 30000"); a.cmd("quit")
        except (ValueError, OSError):
            pass
        launch.wait(60)
        time.sleep(2)
    finally:                                   # never leave 86Box or a capture running
        if launch and launch.poll() is None:
            launch.kill(); launch.wait(10)
        time.sleep(2)
        for p in caps:
            p.terminate()
        time.sleep(1)

    deny = open(f"{ev}/sandbox-deny.log").read()
    got = set(re.findall(r"network-outbound remote:\*:(\d+)", deny)) | (
        {"mDNSResponder"} if "mDNSResponder" in deny and "deny" in deny else set())
    en0 = sh(f"tcpdump -nr {ev}/en0.pcap 'ip and (host 1.1.1.1 or (host 192.168.1.1 and tcp port 80) "
             f"or net 10.64.0.0/15)' 2>/dev/null | wc -l").stdout.strip()
    lo0 = sh(f"tcpdump -nr {ev}/lo0.pcap 'dst port 5402 or dst port 5404 or dst port 5500 or dst port 22 or dst port 3080 or dst port 5001' "
             f"2>/dev/null | wc -l").stdout.strip()
    ok = done and DENY_WANT <= got and en0 == "0" and lo0 == "0"
    dialled = trace.count("DIAL ")
    N = 13  # dials in T1N.BAT
    ok = ok and dialled == N
    # each DIAL.BAT waits ~26 s (20 s after ATDT, 3 s after +++, 3 s after ATH); a batch that runs faster skipped the
    # waits (Win98 SE has no CHOICE.COM: the 2026-12-07 automated runs dialled without dwelling)
    MIN_SECS = N * 24
    ok = ok and batch_secs >= MIN_SECS
    summary = (f"T1-N automated run {t0}; batch finished: {done}; dials traced on COM1: {dialled}/{N}; "
               f"batch {batch_secs}s (need >= {MIN_SECS}s of dial dwell)\n"
               f"sandbox denies: {sorted(got)} (want {sorted(DENY_WANT)})\n"
               f"en0 packets to targets: {en0}; lo0 SYNs to denied ports: {lo0}\n"
               f"result: {'passed' if ok else 'FAILED'}\n")
    open(f"{ev}/SUMMARY.txt", "w").write(summary)
    print(summary, end="")
    sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()

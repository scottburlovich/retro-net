#!/usr/bin/python3 -I
"""/usr/local/sbin/sbbs-setup: configure the Synchronet install in /sbbs for RetroNet (Phase 7, D15). Idempotent.
Usage (root): sbbs-setup [--dry-run]       secrets from /etc/retro-isp/sbbs.env (SBBS_SYSPASS, SBBS_SYSOP_PASS)
- every server binds 127.0.0.1; the terminal server takes Telnet on 127.0.0.1:2323 only (retro-sbbs-line is its
  only client), one node, no RLogin/SSH, no host lookups; Mail, FTP, Web and Services servers off
- system name, location, internet address, sysop and the system password; new users: alias, real name, location (no gender,
  birth date, handle or shell questions; no Avatar Chooser at sign-up); the first account is NightOwl (level 90),
  so no caller becomes sysop
- the RetroNet files in /srv/retro-bbs/files are added to the file directory MAIN_FILES (lib Main)
Ini edits keep each file's layout: only the value after '=' changes; a missing key is added under its section.
Prints each change. Inverse: the .bak-<time> copies it leaves, or restore the checkpoint.
  sbbs-setup --self-test"""
import os, re, shutil, subprocess, sys, tempfile, time

SBBS = "/sbbs"
QUESTIONS = (1 << 0) | (1 << 1) | (1 << 10) | (1 << 16) | (1 << 17) | (1 << 18) | (1 << 22)  # UQ_* (src/sbbs3/sbbsdefs.h)

def set_keys(path, changes, dry):
    """changes: {(section or None, key): value}. Returns the list of changed keys."""
    pending, done, sec, out = dict(changes), [], None, []
    def add_missing():  # keys of the section we are leaving that it never had
        for (s, k), v in [(sk, v) for sk, v in pending.items() if sk[0] == sec]:
            out.append(f"\t{k} = {v}"); done.append(f"[{s}] {k} = {v} (added)"); del pending[(s, k)]
    for l in open(path, encoding="latin-1").read().split("\n"):
        m = re.match(r"\s*\[([^\]]+)\]", l)
        if m:
            add_missing(); sec = m.group(1)
        m = re.match(r"(\s*)([^;=\s][^=]*?)(\s*=\s*)(.*)$", l)
        if m and (sec, m.group(2)) in pending:
            v = pending.pop((sec, m.group(2)))
            if m.group(4).strip() != str(v):
                l = f"{m.group(1)}{m.group(2)}{m.group(3)}{v}"; done.append(f"[{sec}] {m.group(2)} = {v}")
        out.append(l)
    add_missing()
    if pending:
        raise SystemExit(f"{path}: sections not found for {sorted(pending)}")
    if done and not dry:
        shutil.copy2(path, f"{path}.bak-{time.strftime('%Y%m%dT%H%M%S')}")
        open(path, "w", encoding="latin-1").write("\n".join(out))
    return done

def jsexec(*args):
    return subprocess.run([f"{SBBS}/exec/jsexec", "-c", f"{SBBS}/ctrl", *args], capture_output=True, text=True,
                          env={**os.environ, "SBBSCTRL": f"{SBBS}/ctrl"})

def main():
    if sys.argv[1:] == ["--self-test"]:
        return self_test()
    dry = "--dry-run" in sys.argv
    env = dict(l.strip().split("=", 1) for l in open("/etc/retro-isp/sbbs.env") if "=" in l)
    ch = set_keys(f"{SBBS}/ctrl/sbbs.ini", {
        ("Global", "Interface"): "127.0.0.1",
        ("BBS", "TelnetInterface"): "127.0.0.1", ("BBS", "TelnetPort"): "2323",
        ("BBS", "RLoginInterface"): "127.0.0.1", ("BBS", "SSHInterface"): "127.0.0.1",
        ("BBS", "Options"): "XTRN_MINIMIZED | NO_HOST_LOOKUP", ("BBS", "LastNode"): "1",
        ("Mail", "AutoStart"): "false", ("FTP", "AutoStart"): "false", ("Web", "AutoStart"): "false",
        ("Services", "AutoStart"): "false"}, dry)
    ch += set_keys(f"{SBBS}/ctrl/main.ini", {
        (None, "name"): "RetroNet BBS", (None, "qwk_id"): "RETRONET", (None, "location"): "Lab City",
        (None, "operator"): "NightOwl", (None, "password"): env["SBBS_SYSPASS"], (None, "new_install"): "false",
        ("newuser", "questions"): hex(QUESTIONS)}, dry)
    ch += set_keys(f"{SBBS}/ctrl/msgs.ini", {("Internet", "addr"): "bbs.retronet.test"}, dry)
    # the Avatar Chooser ran for every new ANSI caller (event 3 = new user); still on the External programs menu
    ch += set_keys(f"{SBBS}/ctrl/xtrn.ini", {("prog:MAIN:AVATCHOO", "event"): "0"}, dry)
    for c in ch:
        print("set", c.replace(env["SBBS_SYSPASS"], "<SBBS_SYSPASS>"))
    names = f"{SBBS}/data/user/name.dat"
    if not os.path.exists(names) or os.path.getsize(names) == 0:
        print("create user 1: NightOwl (level 90)")
        if not dry:
            os.makedirs(f"{SBBS}/data/user", exist_ok=True)  # sbbs creates its data tree only at first start
            # not "Sysop": ctrl/alias.cfg maps it to user 1, and text/name.can bans names containing "sysop"
            r = jsexec("makeuser.js", "NightOwl", "-P", env["SBBS_SYSOP_PASS"], "-S", "90", "-R", "Night Owl",
                       "-L", "Lab City")
            if r.returncode or "already exists" in r.stdout or not os.path.exists(names):
                raise SystemExit(f"makeuser: {r.stdout}{r.stderr}")
    d = f"{SBBS}/data/dirs/text"  # dir TEXT of lib Main (ctrl/file.ini)
    new = [f for f in sorted(os.listdir("/srv/retro-bbs/files")) if not os.path.exists(f"{d}/{f}")]
    print("add files to TEXT:", new or "none")
    if new and not dry:
        os.makedirs(d, exist_ok=True)
        for f in new:
            shutil.copy2(f"/srv/retro-bbs/files/{f}", d)
        with open(f"{d}/FILES.BBS", "w") as lst:  # descriptions at column 14
            lst.write("FOXTEST.TXT  24 KB plain-text test file for ZMODEM downloads\r\n"
                      "RETRONET.TXT RetroNet subscriber guide: numbers, settings, services\r\n")
        r = jsexec("addfiles.js", "TEXT", "-from=Sysop", "FILES.BBS", "13")
        print("addfiles:", (r.stdout + r.stderr).strip().splitlines()[-1:])
    if not dry:
        subprocess.run(["chown", "-R", "sbbs:sbbs", f"{SBBS}/ctrl", f"{SBBS}/data"], check=True)

def self_test():
    d = tempfile.mkdtemp(); p = f"{d}/t.ini"
    open(p, "w").write("name=My BBS\n[BBS]\tTerminal\n\tTelnetPort = 23\n\t; Options = X\n\tOptions = A\n[Web]\n\tPort = 80\n")
    ch = set_keys(p, {(None, "name"): "RetroNet BBS", ("BBS", "TelnetPort"): "2323", ("BBS", "Options"): "B",
                      ("BBS", "LastNode"): "1", ("Web", "AutoStart"): "false"}, False)
    t = open(p).read()
    assert "name=RetroNet BBS\n" in t and "\tTelnetPort = 2323\n" in t and "\t; Options = X\n\tOptions = B\n" in t, t
    assert "\tLastNode = 1\n[Web]" in t and t.endswith("\tAutoStart = false"), t
    assert len(ch) == 5 and set_keys(p, {("BBS", "TelnetPort"): "2323"}, False) == []
    print("sbbs-setup self-test passed")

if __name__ == "__main__":
    main()

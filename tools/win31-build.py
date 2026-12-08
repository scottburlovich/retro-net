#!/usr/bin/env python3
"""Build a Windows 3.1 + Trumpet Winsock 3.0 dial-up subscriber from the owner's floppy images (Phase 11.5).
Usage: win31-build.py [--dry-run] <machine-name> <evidence-dir> [--user PPPUSER] [--number N]
  Creates ~/RetroLab/machines/<name> from machines/templates/win31-dialup.cfg.tmpl (refuses if it exists or if the
  host has < 100 GiB free), then with the automation socket and no human input:
    BIOS boot order A,C -> MS-DOS 6.22 Setup (3 disks) -> Windows 3.1 Express Setup (6 disks, no printer, no
    tutorial) -> Trumpet Winsock 3.0 into C:\\TRUMPET from a folder floppy (unpacked on the host from the owner's
    5.25" disk: its *.??_ files are gzip) with TRUMPWSK.INI holding automatic login and the PPP account (Trumpet's
    encoded form, from local/secrets/win31-trumpet.env) -> TRUMPWSK.INI checked over COM1.
  Media: ../retro-net-media/*.7z, extracted to local/media/{dos622,win31,trumpet30} (git-ignored) when missing.
  The PPP account is never printed. Default user dialtest2, number 5550142.
  Inverse: move ~/RetroLab/machines/<name> and ~/RetroLab/build/<name>-setup aside (they hold the guest disk and the
  rendered INI)."""
import gzip, os, shutil, subprocess, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "auto86"))
sys.path.insert(0, os.path.dirname(__file__))
import auto86, guest, fat12

REPO = guest.REPO; LAB = guest.LAB
MEDIA = os.path.join(REPO, "local", "media")
OWNER = os.path.expanduser("~/development/retro-net-media")
ARCHIVES = {"dos622": "Microsoft MS-DOS 6.22 Plus Enhanced Tools (3.5).7z",
            "win31": "Microsoft Windows 3.1 (3.10.103) (3.5).7z",
            "trumpet30": "Trumpet Winsock 3.0 (5.25).7z"}
# Trumpet's compressed names -> real names (the installer's own table is inside LLATSNI.EXE)
TRUMPET = {"BYE.CM_": None, "HOSTS._": "HOSTS", "LOGIN.CM_": None, "MODEM.CM_": "MODEM.CMD",
           "PROFILE.CM_": "PROFILE.CMD", "PROFILE.RE_": "PROFILE.RES", "PROTOCOL._": "PROTOCOL", "SERVER.CM_": "SERVER.CMD",
           "SERVICES._": "SERVICES", "TCPMAN.EX_": "TCPMAN.EXE", "TCPMETER.EX_": "TCPMETER.EXE", "TRUMPDIG.EX_": "TRUMPDIG.EXE",
           "TRUMPHOP.EX_": "TRUMPHOP.EXE", "TRUMPING.EX_": "TRUMPING.EXE", "TWSK16.DL_": "TWSK16.DLL",
           "WINSOCK.DL_": "WINSOCK.DLL", "WSOCK32.DL_": "WSOCK32.DLL", "LICENSE.TXT": "LICENSE.TXT",
           "README.TXT": "README.TXT", "TRUMPWSK.HLP": "TRUMPWSK.HLP"}  # BYE/LOGIN: lab versions; installer files left out

def media():
    for d, arc in ARCHIVES.items():
        if not os.path.isdir(f"{MEDIA}/{d}"):
            os.makedirs(f"{MEDIA}/{d}")
            subprocess.run(["bsdtar", "-xf", f"{OWNER}/{arc}", "-C", f"{MEDIA}/{d}", "--strip-components", "1"], check=True)

def render(name, build, user, number):
    m = f"{LAB}/machines/{name}"
    os.makedirs(m)
    cfg = open(f"{REPO}/machines/templates/win31-dialup.cfg.tmpl").read().replace("@MACHINE_DIR@", m)
    open(f"{m}/86box.cfg", "w").write(cfg)
    shutil.copy(f"{REPO}/machines/templates/phonebook.txt", m)
    os.makedirs(build)
    disk = fat12.Fat(open(f"{MEDIA}/trumpet30/disk1.img", "rb").read())
    for n, attr, _, _ in disk.dir():
        if TRUMPET.get(n):
            data = disk.read(n)
            open(f"{build}/{TRUMPET[n]}", "wb").write(gzip.decompress(data) if n.endswith("_") else data)
    t = f"{REPO}/machines/templates/win31"
    for f in ("INSTALL.BAT", "DIAL.BAT", "BYE.CMD"):
        shutil.copy(f"{t}/{f}", build)
    enc = trumpet_account(user)
    ini = open(f"{t}/TRUMPWSK.INI", newline="").read().replace("dial-option=0", "dial-option=1")
    ini += f"ppp-username={enc['TRUMPET_PPP_USERNAME']}\r\nppp-password={enc['TRUMPET_PPP_PASSWORD']}\r\n"
    fd = os.open(f"{build}/TRUMPWSK.INI", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    os.write(fd, ini.encode("latin1")); os.close(fd)
    open(f"{build}/LOGIN.CMD", "wb").write(open(f"{t}/LOGIN.CMD", "rb").read().replace(b"@NUMBER@", number.encode()))
    return m

def trumpet_account(user):
    """Trumpet keeps ppp-username/ppp-password encoded (position-dependent; the scheme isn't published), so the
    account is captured once from its PPP Options dialog into local/secrets/win31-trumpet.env (git-ignored)."""
    p = f"{REPO}/local/secrets/win31-trumpet.env"
    enc = dict(l.rstrip("\r\n").split("=", 1) for l in open(p, encoding="latin1") if "=" in l and not l.startswith("#"))
    if enc.get("TRUMPET_USER") != user:
        sys.exit(f"{p} holds the account for {enc.get('TRUMPET_USER')}, not {user}")
    return enc

def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    dry = "--dry-run" in sys.argv
    opt = lambda k, d=None: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else d
    user, number = opt("--user", "dialtest2"), opt("--number", "5550142")
    for v in (user, number):
        if v in args:
            args.remove(v)
    if len(args) != 2:
        sys.exit(__doc__)
    name, ev = args[0], os.path.abspath(args[1])
    m = f"{LAB}/machines/{name}"; build = f"{LAB}/build/{name}-setup"
    print(f"machine {m}; setup files {build}; media {MEDIA}; user {user}; number {number}; evidence {ev}")
    if dry:
        return
    for p in (m, build):
        if os.path.exists(p):
            sys.exit(f"refusing: {p} exists")
    if shutil.disk_usage(LAB).free < 100 * 1024**3:
        sys.exit("refusing: < 100 GiB free")
    media()
    render(name, build, user, number)
    t0 = time.time()
    g = guest.Guest.launch(m, ev)
    a = g.a
    log = open(f"{ev}/build.log", "a")
    def note(s):
        line = f"{time.strftime('%T')} +{int(time.time() - t0)}s {s}"; print(line); log.write(line + "\n"); log.flush()
    def prompt(text, ms=120000):
        if not a.wait_text(text, ms):
            g.shot(f"stuck-{int(time.time())}")
            raise SystemExit(f"timeout waiting for {text!r}")
    def screen():
        r = a.cmd("text", check=False)
        return "".join(bytes.fromhex(x).decode("cp437") for x in r["chars"]) if r.get("ok") else None
    def until_text(ms=60000):  # Windows leaves graphics mode
        for _ in range(ms // 1000):
            a.cmd("step 1000")
            if a.cmd("text", check=False).get("ok"):
                return
        g.shot(f"stuck-{int(time.time())}"); raise SystemExit("still in graphics mode")
    def com1_ini():
        pos = a.cmd("serial read 1 0")["pos"]
        a.type("COPY C:\\TRUMPET\\TRUMPWSK.INI COM1\n"); a.cmd("step 4000")
        return bytes.fromhex(a.cmd(f"serial read 1 {pos}")["data"]).decode("latin1")

    try:
        a.cmd(f"fdd load 0 {MEDIA}/dos622/Disk1.img")
        a.cmd("ff on")
        guest.award_boot_a_first(a, prompt); note("BIOS: boot sequence A,C saved")
        prompt("To set up MS-DOS now, press ENTER"); a.type("\n")
        prompt("Configure unallocated disk space"); a.type("\n")
        prompt("Setup will restart your computer now"); a.type("\n"); note("DOS Setup: partition")
        prompt("The settings are correct", 180000); a.type("\n")
        prompt("C:\\DOS"); a.type("\n"); note("DOS Setup: copying")
        for d in (2, 3):
            prompt(f"Setup Disk #{d}", 300000); a.cmd(f"fdd load 0 {MEDIA}/dos622/Disk{d}.img"); a.type("\n")
        prompt("Remove disks from all floppy disk drives", 300000); a.cmd("fdd eject 0"); a.type("\n")
        prompt("MS-DOS 6.22 is now installed"); a.type("\n"); note("DOS installed")
        prompt("C:\\>", 120000); g.shot("dos")

        a.cmd(f"fdd load 0 {MEDIA}/win31/Disk01.img"); a.type("A:\\SETUP\n")
        prompt("To set up Windows now, press ENTER", 120000); a.type("\n")
        prompt("To use Express Setup, press ENTER"); a.type("\n"); note("Windows Setup: express")
        for _ in range(200):                                   # DOS-mode copy: asks for disk 2, then goes graphical
            a.cmd("step 2000")
            s = screen()
            if s is None:
                break
            if "Disk #2" in s or "Disk 2" in s:
                a.cmd(f"fdd load 0 {MEDIA}/win31/Disk02.img"); a.type("\n"); a.cmd("step 3000")
        else:
            raise SystemExit("Windows Setup never went graphical")
        a.cmd("step 8000"); g.shot("w31-name")
        a.type("Dial Test\tRetroNet Subscriber\n"); a.cmd("step 3000"); a.type("\n"); note("Windows Setup: name")
        # Disks 3-6: the copy screen changes every few seconds (file names, progress bar); an unchanged screen for
        # 3 shots in a row is the "Please Insert the disk" dialog, or after disk 6 the printer dialog.
        nxt, last, same = 3, None, 0
        for i in range(600):
            a.cmd("step 5000"); g.shot("cur")
            frame = open(f"{ev}/cur.png", "rb").read()
            same = same + 1 if frame == last else 0; last = frame
            if same >= 2:
                if nxt > 6:
                    break
                g.shot(f"w31-disk{nxt}")
                a.cmd(f"fdd load 0 {MEDIA}/win31/Disk0{nxt}.img"); a.type("\n"); note(f"Windows Setup: disk {nxt}")
                nxt, same, last = nxt + 1, 0, None
        else:
            raise SystemExit("Windows Setup: no printer dialog")
        a.cmd("fdd eject 0"); g.shot("w31-printer")
        a.type("\n"); a.cmd("step 15000"); g.shot("w31-apps")      # No Printer Attached
        a.type("\n"); a.cmd("step 15000"); g.shot("w31-tutorial")  # EDIT.COM = MS-DOS Editor
        a.press("alt", "s"); a.cmd("step 8000"); g.shot("w31-exit")  # Skip Tutorial
        a.press("alt", "d"); until_text(); note("Windows installed")  # Return to MS-DOS
        a.cmd("reset hard"); prompt("C:\\>", 120000)

        a.cmd(f"fdd load 0 {build}"); a.type("A:\\INSTALL\n"); prompt("RETRO-TRUMPET-INSTALLED", 120000)
        a.cmd("step 5000")                                         # COMMAND.COM still reads the batch's end from A:
        if "Abort, Retry" in (screen() or ""):
            g.shot("stuck-install"); raise SystemExit("DOS error prompt after INSTALL.BAT")
        a.cmd("fdd eject 0"); note("Trumpet installed")
        prompt("C:\\>", 30000)
        ini = com1_ini()
        keys = dict(l.split("=", 1) for l in ini.splitlines() if "=" in l)
        if keys.get("dial-option") != "1" or not keys.get("ppp-username") or not keys.get("ppp-password"):
            raise SystemExit("TRUMPWSK.INI in the guest lacks dial-option=1 or the PPP account")
        note("TRUMPWSK.INI checked over COM1: automatic login, PPP account present (values not logged)")
        g.shot("done")
        a.cmd("quit")                                              # at C:\> with SMARTDRV /X: nothing unwritten
        g.proc.wait(60)
    except BaseException:
        g.close(); raise
    note("powered off")

if __name__ == "__main__":
    main()

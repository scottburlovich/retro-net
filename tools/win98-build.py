#!/usr/bin/env python3
"""Build a Win98 SE subscriber from the owner's media with no human input (Phase 8, E8-2/E8-3/E8-4).
Usage: win98-build.py [--dry-run] <machine-name> <evidence-dir> [--baud N] [--user PPPUSER]
  Creates ~/RetroLab/machines/<name> from machines/templates/win98-dialup.cfg.tmpl (refuses if it exists),
  boots the DOS 6.22 + OAKCDROM floppy, drives FDISK/FORMAT with the automation socket, runs Win98 setup from
  a rendered MSBATCH.INF (product key from local/secrets/win98.env), ejects the floppy once setup is graphical,
  and waits for C:\\RETRO\\SETUP2.BAT (RunOnce) to report RETRO-DONE on COM1.
  Boot floppy: ~/RetroLab/build/dos622-cdboot.img (built per docs/runbooks/win98-dun-setup.md step 2)."""
import os, shutil, subprocess, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "auto86"))
import auto86, guest

REPO = guest.REPO; LAB = guest.LAB
ISO = os.path.expanduser("~/development/retro-net-media/Windows 98 SE (101 - Retail Full).iso")
FLOPPY = f"{LAB}/build/dos622-cdboot.img"

def render(name, baud, build, user):
    m = f"{LAB}/machines/{name}"
    cfg = open(f"{REPO}/machines/templates/win98-dialup.cfg.tmpl").read()
    cfg = cfg.replace("@MACHINE_DIR@", m).replace("@WIN98_ISO@", ISO)
    if baud:
        cfg = "\n".join(f"baudrate = {baud}" if l.startswith("baudrate =") else l for l in cfg.split("\n"))
    os.makedirs(m)
    open(f"{m}/86box.cfg", "w").write(cfg)
    shutil.copy(f"{REPO}/machines/templates/phonebook.txt", m)
    subprocess.run(["cp", "-c", FLOPPY, f"{m}/dos622-cdboot.img"], check=True)  # the cfg template mounts this name
    # setup files for C:\RETRO (mounted later as a folder floppy)
    os.makedirs(build, exist_ok=True)
    key = dict(l.strip().split("=", 1) for l in open(f"{REPO}/local/secrets/win98.env") if "=" in l)["WIN98_PRODUCT_KEY"]
    inf = open(f"{REPO}/machines/templates/msbatch.inf.tmpl").read()
    inf = inf.replace("@PRODUCT_KEY@", key).replace("@MACHINE@", name.upper().replace("-", "")[:15])
    open(f"{build}/MSBATCH.INF", "w", newline="\r\n").write(inf)
    for f in os.listdir(f"{REPO}/machines/templates/retro"):  # CRLF files; DUN.REG gets the PPP user name
        data = open(f"{REPO}/machines/templates/retro/{f}", "rb").read().replace(b"@DUN_USER@", user.encode())
        open(f"{build}/{f}", "wb").write(data)
    return m

def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    dry = "--dry-run" in sys.argv
    opt = lambda k, d=None: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else d
    baud, user = opt("--baud"), opt("--user", "dialtest")
    for v in (baud, user):
        if v in args:
            args.remove(v)
    if len(args) != 2:
        sys.exit(__doc__)
    name, ev = args[0], os.path.abspath(args[1])
    m = f"{LAB}/machines/{name}"; build = f"{LAB}/build/{name}-setup"
    print(f"machine {m}; setup files {build}; floppy {FLOPPY}; ISO {ISO}; evidence {ev}")
    if dry:
        return
    if os.path.exists(m):
        sys.exit(f"refusing: {m} exists")
    if shutil.disk_usage(LAB).free < 100 * 1024**3:
        sys.exit("refusing: < 100 GiB free")
    render(name, baud, build, user)
    t0 = time.time()
    g = guest.Guest.launch(m, ev)
    a = g.a
    log = open(f"{ev}/build.log", "a")
    def note(s):
        line = f"{time.strftime('%T')} +{int(time.time() - t0)}s {s}"; print(line); log.write(line + "\n"); log.flush()

    try:
        a.cmd(f"fdd load 0 {m}/dos622-cdboot.img")
        a.cmd("ff on")
        def prompt(text, ms=120000):
            if not a.wait_text(text, ms):
                g.shot(f"stuck-{int(time.time())}")
                raise SystemExit(f"timeout waiting for {text!r}")
        # TX97 Award BIOS: fresh NVRAM stops at F1, and the default Boot Sequence is C,A (FDISK's MBR then
        # wins over the floppy). Enter setup, set A,C, save.
        for _ in range(300):
            a.press("del"); a.cmd("step 100")
            if a.wait_text("SAVE & EXIT SETUP", 1):
                break
        else:
            prompt("SAVE & EXIT SETUP", 1)
        a.press("down"); a.press("enter"); prompt("Boot Sequence", 10000)  # the main menu also says "BIOS FEATURES SETUP"
        for _ in range(5):
            a.press("down")
        for _ in range(8):
            if a.wait_text("Boot Sequence              : A,C", 200):
                break
            a.press("pgdn")
        else:
            prompt("Boot Sequence              : A,C", 1)
        a.press("esc"); prompt("SAVE & EXIT SETUP", 10000)
        a.press("f10"); prompt("(Y/N)", 10000); a.type("Y\n"); note("BIOS: boot sequence A,C saved")
        prompt("A:\\>"); note("DOS booted")
        # each wait names text only its own screen has: the previous screen is still shown when keys are queued
        a.type("FDISK\n"); prompt("Enter choice"); a.type("1\n")        # Create DOS partition
        prompt("Create DOS Partition or Logical"); a.type("1\n")       # Primary DOS partition
        prompt("partition active (Y/N)", 60000); a.type("Y\n")         # maximum size, make active
        prompt("System will now restart", 120000); note("FDISK done"); g.shot("fdisk")  # max-size primary goes straight here
        a.type(" "); a.cmd("step 3000"); a.cmd("reset hard")           # the key makes FDISK write the MBR; its warm reboot then tries C: first
        prompt("A:\\>"); a.type("FORMAT C: /U /V:RETRO\n")
        prompt("Proceed with Format (Y/N)"); a.type("Y\n")
        prompt("Volume Serial Number", 600000); a.cmd("step 2000"); note("FORMAT done"); g.shot("format")
        a.cmd(f"fdd load 0 {build}")                                    # folder floppy with MSBATCH.INF + C:\RETRO files
        a.type("MD C:\\RETRO\n"); a.cmd("step 1000"); a.type("COPY A:\\*.* C:\\RETRO\n"); prompt("file(s) copied", 60000)
        a.cmd(f"fdd load 0 {m}/dos622-cdboot.img")                     # COMMAND.COM reloads from A: (COMSPEC)
        a.cmd("step 1000")
        a.type("D:\\WIN98\\SETUP C:\\RETRO\\MSBATCH.INF /IS /IE /IM /ID\n"); note("setup started")
        for _ in range(1200):                                            # graphical stage: `text` fails outside text modes
            a.cmd("step 1000")
            if not a.cmd("text", check=False).get("ok"):
                break
        else:
            prompt("never-matches", 1)
        a.cmd("step 5000"); a.cmd("fdd eject 0")                         # before setup's first reboot (boot order A,C)
        note("setup graphical"); g.shot("setup-gui")
        shots, same, last = 0, 0, None
        while not g.wait_com1("RETRO-DONE", 120000):
            shots += 1; g.shot(f"progress-{shots:03d}")
            t = a.cmd("text", check=False)                               # a DOS error prompt never clears by itself
            if t.get("ok") and any(b"Abort, Retry" in bytes.fromhex(r) for r in t["chars"]):
                raise SystemExit(f"DOS error prompt on screen; see progress-{shots:03d}.png")
            frame = open(f"{ev}/progress-{shots:03d}.png", "rb").read()
            same = same + 1 if frame == last else 0; last = frame
            if same >= 4:                                                # 10 emulated minutes without a pixel changing
                raise SystemExit(f"screen unchanged for 5 progress shots; see progress-{shots:03d}.png")
            if shots > 90:
                raise SystemExit("no RETRO-DONE after 180 emulated minutes; see progress screenshots")
        note("RETRO-DONE"); g.shot("done")
        a.cmd("step 120000"); g.shot("settled")                           # RunOnce runs inside Setup's last stage
        a.type("\n"); a.cmd("step 30000"); g.shot("first-logon")           # Setup restarts to the logon: empty password
                                                                          # = no prompt on later boots, and a PWL for DUN
        for k, ms in (("\n", 3000), ("\n", 3000), (" ", 500), ("\n", 8000), ("\n", 8000), ("\n", 45000)):
            a.type(k); a.cmd(f"step {ms}")  # PnP Monitor wizard: Next, Next, untick floppy, Next, Next, Finish
        g.shot("desktop")
        open(f"{ev}/com1.txt", "wb").write(g.com1())
        g.shutdown()
    except BaseException:
        g.close(); raise
    note("shut down")

if __name__ == "__main__":
    main()

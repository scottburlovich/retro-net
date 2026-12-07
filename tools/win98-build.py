#!/usr/bin/env python3
"""Build a Win98 SE subscriber from the owner's media with no human input (Phase 8, E8-2/E8-3/E8-4).
Usage: win98-build.py [--dry-run] <machine-name> <evidence-dir> [--baud N]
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

def render(name, baud, build):
    m = f"{LAB}/machines/{name}"
    cfg = open(f"{REPO}/machines/templates/win98-dialup.cfg.tmpl").read()
    cfg = cfg.replace("@MACHINE_DIR@", m).replace("@WIN98_ISO@", ISO)
    if baud:
        cfg = "\n".join(f"baudrate = {baud}" if l.startswith("baudrate =") else l for l in cfg.split("\n"))
    os.makedirs(m)
    open(f"{m}/86box.cfg", "w").write(cfg)
    shutil.copy(f"{REPO}/machines/templates/phonebook.txt", m)
    subprocess.run(["cp", "-c", FLOPPY, f"{m}/boot.img"], check=True)
    # setup files for C:\RETRO (mounted later as a folder floppy)
    os.makedirs(build, exist_ok=True)
    key = dict(l.strip().split("=", 1) for l in open(f"{REPO}/local/secrets/win98.env") if "=" in l)["WIN98_PRODUCT_KEY"]
    inf = open(f"{REPO}/machines/templates/msbatch.inf.tmpl").read()
    inf = inf.replace("@PRODUCT_KEY@", key).replace("@MACHINE@", name.upper().replace("-", "")[:15])
    open(f"{build}/MSBATCH.INF", "w", newline="\r\n").write(inf)
    for f in os.listdir(f"{REPO}/machines/templates/retro"):
        shutil.copy(f"{REPO}/machines/templates/retro/{f}", build)
    return m

def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    dry = "--dry-run" in sys.argv
    baud = sys.argv[sys.argv.index("--baud") + 1] if "--baud" in sys.argv else None
    if baud:
        args.remove(baud)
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
    render(name, baud, build)
    t0 = time.time()
    g = guest.Guest.launch(m, ev)
    a = g.a
    log = open(f"{ev}/build.log", "a")
    def note(s):
        line = f"{time.strftime('%T')} +{int(time.time() - t0)}s {s}"; print(line); log.write(line + "\n"); log.flush()

    a.cmd(f"fdd load 0 {m}/boot.img")
    a.cmd("ff on")
    def prompt(text, ms=120000):
        if not a.wait_text(text, ms):
            g.shot(f"stuck-{int(time.time())}")
            raise SystemExit(f"timeout waiting for {text!r}")
    prompt("A:\\>"); note("DOS booted")
    a.type("FDISK\n"); prompt("Enter choice"); a.type("1\n")        # Create DOS partition
    prompt("Enter choice"); a.type("1\n")                            # Primary DOS partition
    prompt("(Y/N)", 60000); a.type("Y\n")                            # maximum size, make active
    prompt("Press any key", 120000); note("FDISK done"); g.shot("fdisk")
    a.cmd("reset hard")
    prompt("A:\\>"); a.type("FORMAT C: /U /V:RETRO\n")
    prompt("(Y/N)"); a.type("Y\n")
    prompt("A:\\>", 600000); note("FORMAT done"); g.shot("format")
    a.cmd(f"fdd load 0 {build}")                                    # folder floppy with MSBATCH.INF + C:\RETRO files
    a.type("MD C:\\RETRO\n"); a.type("COPY A:\\*.* C:\\RETRO\n"); prompt("file(s) copied", 60000)
    a.cmd("fdd eject 0")
    a.type("D:\\WIN98\\SETUP C:\\RETRO\\MSBATCH.INF /IS /IE /IM /ID\n"); note("setup started")
    for _ in range(600):                                             # wait for the graphical stage
        a.cmd("step 1000")
        if a.cmd("status").get("bios_mode") != 3:
            break
    note("setup graphical"); g.shot("setup-gui")
    shots = 0
    while not g.wait_com1("RETRO-DONE", 120000):
        shots += 1; g.shot(f"progress-{shots:03d}")
        if shots > 90:
            raise SystemExit("no RETRO-DONE after 180 emulated minutes; see progress screenshots")
    note("RETRO-DONE"); g.shot("done")
    open(f"{ev}/com1.txt", "wb").write(g.com1())
    g.shutdown()
    note("shut down")

if __name__ == "__main__":
    main()

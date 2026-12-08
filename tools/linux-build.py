#!/usr/bin/env python3
"""Render a period Linux dial-up subscriber machine and its setup folder (Phase 11.5).
Usage: linux-build.py [--dry-run] <machine-name> <cd-path> [--number N]
  Creates ~/RetroLab/machines/<name> from machines/templates/linux-dialup.cfg.tmpl with <cd-path> in the CD drive
  (an ISO, or a folder 86Box serves as a virtual CD), and ~/RetroLab/build/<name>-setup (mode 0700) holding
  machines/templates/linux/* rendered for the PPP account in local/secrets/ppp.env and the "dial" user in
  local/secrets/linux-guests.env. Refuses if either exists or the host has < 100 GiB free. Secrets are never printed.
  The OS install itself is interactive (docs/runbooks/linux-subscribers.md); afterwards load the setup folder as a
  CD, mount /dev/hdc on /mnt/floppy and run `sh /mnt/floppy/setup.sh` as root.
  Inverse: move both folders aside (they hold the guest disk and the rendered secrets)."""
import os, shutil, sys

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
LAB = os.path.expanduser("~/RetroLab")
T = f"{REPO}/machines/templates"

def env(name):
    return dict(l.strip().split("=", 1) for l in open(f"{REPO}/local/secrets/{name}") if "=" in l and not l.startswith("#"))

def private(path, text):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    os.write(fd, text.encode()); os.close(fd)

def main():
    args = [a for a in sys.argv[1:] if a != "--dry-run"]
    number = "5550142"
    if "--number" in args:
        i = args.index("--number"); number = args[i + 1]; del args[i:i + 2]
    if len(args) != 2:
        sys.exit(__doc__)
    name, cd = args[0], os.path.abspath(args[1])
    m, b = f"{LAB}/machines/{name}", f"{LAB}/build/{name}-setup"
    print(f"machine {m}; CD {cd}; setup folder {b}; number {number}")
    if "--dry-run" in sys.argv:
        return
    for p in (m, b):
        if os.path.exists(p):
            sys.exit(f"refusing: {p} exists")
    if shutil.disk_usage(LAB).free < 100 * 1024**3:
        sys.exit("refusing: < 100 GiB free")
    ppp, guest = env("ppp.env"), env("linux-guests.env")
    os.makedirs(m)
    cfg = open(f"{T}/linux-dialup.cfg.tmpl").read().replace("@MACHINE_DIR@", m).replace("@CD@", cd)
    open(f"{m}/86box.cfg", "w").write(cfg)
    shutil.copy(f"{T}/phonebook.txt", m)
    os.makedirs(b, mode=0o700)
    L = f"{T}/linux"
    shutil.copy(f"{L}/XF86Config", f"{b}/xf86conf")
    for f in ("setup.sh", "dialup", "hangup"):
        shutil.copy(f"{L}/{f}", b)
    open(f"{b}/peer", "w").write(open(f"{L}/retronet.peer").read().replace("@PPP_USER@", ppp["PPP_USER"]))
    open(f"{b}/chat", "w").write(open(f"{L}/chat-retronet").read().replace("@NUMBER@", number))
    private(f"{b}/secrets", f"# client server secret IP\n{ppp['PPP_USER']} retronas {ppp['PPP_PASS']} *\n")
    private(f"{b}/user", f"GUEST_USER={guest['GUEST_USER']}\nGUEST_USER_PASS={guest['GUEST_USER_PASS']}\n")
    print("rendered; boot the installer from", cd)

if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Period apps on a Win98 subscriber (Phase 11.6): Netscape Communicator 4.03, Eudora Pro 2.1.2, WS_FTP LE, mIRC 5.91.
Usage: win98-apps.py [--dry-run] stage
         Builds ~/RetroLab/build/win98-apps/ and win98-apps.iso from the owner's archives in retro-net-media.
       win98-apps.py [--dry-run] [--copied] install <machine-dir> <evidence-dir>
         Mounts the ISO on the machine's CD drive (a clone of win98-e2e: labctl subscriber add), runs D:\\APPS.BAT,
         the WS_FTP installer, Netscape's first-run profile and D:\\POST.BAT, and checks the result on COM1 (offline).
       win98-apps.py --self-test
The owner accepted the four licences (D24): Netscape's setup runs with its own SETUP.INI dialogs switched off,
Eudora's MS Setup files are expanded on the host (SZDD), mIRC is a plain file tree, WS_FTP's installer is driven
with keys. Apps point at the lab's own servers; no passwords are written."""
import os, shutil, struct, subprocess, sys
sys.path.insert(0, os.path.dirname(__file__))
from fat12 import Fat

MEDIA = os.path.expanduser("~/development/retro-net-media")
LAB = os.path.expanduser("~/RetroLab")
STAGE = f"{LAB}/build/win98-apps"
ISO = f"{LAB}/build/win98-apps.iso"
ARCHIVES = {"NS": "Netscape Communicator 4.03 Standard (1997) (ISO).7z",
            "EUDORA": "Eudora Pro 2.1.2 for Windows (1995) (3.5-1.44mb).7z",
            "WSFTP": "WS_FTP LE.7z", "MIRC": "mIRC 5.91.7z"}
# Eudora SETUP.INF [Root] section: what its MS Setup copies into the program folder
EUDORA_ROOT = ["serial.end", "serial.mid", "uignore.tl_", "autocorr.tl_", "serial.mod", "eudora.ini", "serial.nav",
               "ssceamc.tl_", "sscebrc.tl_", "readme.txt", "srialpop.sh_", "sscewd.dl_", "ssceamm.cl_", "sscebrm.cl_",
               "eudora.hl_", "eudora.ex_"]

def szdd(data):
    """Expand an MS COMPRESS (SZDD) file: LZSS, 4 KiB window of spaces, start at 4096-16. Returns (bytes, last char)."""
    if data[:8] != b"SZDD\x88\xf0\x27\x33":
        return data, None
    size = struct.unpack_from("<I", data, 10)[0]
    win, pos, out, i = bytearray(b" " * 4096), 4096 - 16, bytearray(), 14
    while i < len(data) and len(out) < size:
        ctl = data[i]; i += 1
        for bit in range(8):
            if i >= len(data) or len(out) >= size:
                break
            if ctl & (1 << bit):
                b = data[i]; i += 1
                out.append(b); win[pos] = b; pos = (pos + 1) & 4095
            else:
                off = data[i] | ((data[i + 1] & 0xF0) << 4); n = (data[i + 1] & 0x0F) + 3; i += 2
                for k in range(n):
                    b = win[(off + k) & 4095]
                    out.append(b); win[pos] = b; pos = (pos + 1) & 4095
    return bytes(out[:size]), chr(data[9]) if data[9] else None

def crlf(text):
    return text.replace("\r\n", "\n").replace("\n", "\r\n").encode("latin1")

APPS_BAT = r"""@ECHO OFF
REM Phase 11.6: period apps from the RETROAPPS CD (D:), report on COM1
MODE COM1:115200,N,8,1 >NUL
XCOPY D:\EUDORA\*.* C:\EUDORA\ /E /I /Y >NUL
XCOPY D:\MIRC\*.* C:\MIRC\ /E /I /Y >NUL
ATTRIB -R C:\EUDORA\*.* >NUL
ATTRIB -R C:\MIRC\*.* >NUL
RUNDLL32 SETUPX.DLL,InstallHinfSection DefaultInstall 132 D:\APPS.INF
START D:\NS\SETUP.EXE
REM SETUP.EXE hands over to InstallShield and returns at once: wait for the program folder it creates last
REM (PING as the delay: Win98 SE has no CHOICE)
:WAITNS
PING -n 6 127.0.0.1 >NUL
IF NOT EXIST C:\WINDOWS\STARTM~1\PROGRAMS\NETSCA~1\UTILIT~1\NUL GOTO WAITNS
PING -n 21 127.0.0.1 >NUL
ECHO RETRO-APPS-COPIED> COM1
"""

PROXY_BAT = r"""@ECHO OFF
REM Phase 11.10: Netscape uses the RetroNet Web Cache (lab sites pass through it). Run with Netscape closed.
SET P=C:\PROGRA~1\NETSCAPE\USERS\DIALTEST\PREFS.JS
ECHO user_pref("network.proxy.type", 1);>>%P%
ECHO user_pref("network.proxy.http", "cache.retronet.test");>>%P%
ECHO user_pref("network.proxy.http_port", 8080);>>%P%
SET P=
"""

POST_BAT = r"""@ECHO OFF
REM Phase 11.6, after the WS_FTP installer and Netscape's first-run profile: lab settings, then a file check on COM1
MODE COM1:115200,N,8,1 >NUL
COPY D:\WSFTP\WSLAB.INI C:\WS_FTP\WS_FTP.INI >NUL
ATTRIB -R C:\WS_FTP\WS_FTP.INI >NUL
ECHO user_pref("browser.startup.homepage", "http://www.retronet.test/");>>C:\PROGRA~1\NETSCAPE\USERS\DIALTEST\PREFS.JS
CALL D:\PROXY.BAT
REM one COPY to COM1 (back-to-back redirects to COM1 lose lines); COMMAND.COM lines stay under 127 characters
IF EXIST C:\PROGRA~1\NETSCAPE\COMMUN~1\PROGRAM\NETSCAPE.EXE ECHO APP-OK NETSCAPE>> C:\APPS.LOG
IF EXIST C:\EUDORA\EUDORA.EXE ECHO APP-OK EUDORA>> C:\APPS.LOG
IF EXIST C:\MIRC\MIRC.EXE ECHO APP-OK MIRC>> C:\APPS.LOG
IF EXIST C:\WS_FTP\WS_FTP.EXE ECHO APP-OK WS_FTP>> C:\APPS.LOG
FIND "retronet" C:\PROGRA~1\NETSCAPE\USERS\DIALTEST\PREFS.JS >> C:\APPS.LOG
FIND "ftp.retronet.test" C:\WS_FTP\WS_FTP.INI >> C:\APPS.LOG
ECHO RETRO-APPS-DONE>> C:\APPS.LOG
COPY /B C:\APPS.LOG COM1 >NUL
"""

# WS_FTP LE profile file: only the ISP's own site, as an ISP setup disk would ship it (no password saved)
WSFTP_INI = """[_config_]
SESSION=RetroNet
VIEWER=notepad
AUTOSTART=1
MAILADDR=dialtest@retronet.test

[RetroNet]
HOST=ftp.retronet.test
UID=dialtest
PASVMODE=1
"""

APPS_INF = r'''; Phase 11.6: Start menu group for the hand-copied apps (Win9x setupx UpdateInis -> setup.ini -> grpconv)
[Version]
signature="$CHICAGO$"

[DefaultInstall]
UpdateInis=Retro.Links

[Retro.Links]
setup.ini, progman.groups,, "group1=""Internet Apps"""
setup.ini, group1,, """Eudora Pro"",""C:\EUDORA\EUDORA.EXE"""
setup.ini, group1,, """mIRC"",""C:\MIRC\MIRC.EXE"""
'''

# Eudora 2.x [Settings]: the lab mail server; the password is asked for at the first check
EUDORA_SETTINGS = """[Settings]
POPAccount=dialtest@mail.retronet.test
SMTPServer=mail.retronet.test
RealName=RetroNet Subscriber
ReturnAddress=dialtest@retronet.test
"""

MIRC_LAB = """[mirc]
user=RetroNet Subscriber
email=dialtest@retronet.test
nick=retro98
anick=retro98_
host=RetroNet IRCSERVER:irc.retronet.test:6667GROUP:RetroNet

[ident]
active=yes
userid=retro98
system=UNIX
port=113

[Perform]
n0=/join #retronet
"""
# sections of the archive's MIRC.INI that belong to its previous owner (nick, address, ident, channels, a services login)
MIRC_DROP = ("mirc]", "local]", "ident]", "nicklist]", "perform]")

def stage(dry):
    print(f"stage {STAGE} -> {ISO} from {MEDIA}")
    if dry:
        return
    if os.path.exists(STAGE):
        sys.exit(f"refusing: {STAGE} exists (move it aside first)")
    raw = f"{STAGE}.raw"
    for d, a in ARCHIVES.items():
        os.makedirs(f"{raw}/{d}", exist_ok=True)
        subprocess.run(["bsdtar", "-xf", f"{MEDIA}/{a}", "-C", f"{raw}/{d}"], check=True)
    # Netscape: the CD's 32-bit setup folder, with its own SETUP.INI switched to no dialogs
    iso = next(os.path.join(r, f) for r, _, fs in os.walk(f"{raw}/NS") for f in fs if f.upper().endswith(".ISO"))
    os.makedirs(f"{STAGE}/NS")
    subprocess.run(["bsdtar", "-xf", iso, "-C", f"{STAGE}/NS", "--strip-components", "3", "WINDOWS/SETUP/WIN32"],
                   check=True)
    subprocess.run(["chmod", "-R", "u+rwX", f"{STAGE}/NS", raw], check=True)  # the ISO's modes are 0500/0400
    ini = open(f"{STAGE}/NS/SETUP.INI", encoding="latin1").read()
    for k in ("Show Dialogs", "Show License Dialog", "Show Readme Dialog", "Show Finish Dialog"):
        ini = ini.replace(f"{k}=YES", f"{k}=NO")
    open(f"{STAGE}/NS/SETUP.INI", "wb").write(crlf(ini))
    # Eudora: expand the [Root] files from the two install floppies
    os.makedirs(f"{STAGE}/EUDORA")
    imgs = [Fat(open(os.path.join(r, f), "rb").read()) for r, _, fs in os.walk(f"{raw}/EUDORA") for f in sorted(fs)
            if f.lower() in ("disk01.img", "disk02.img")]
    for name in EUDORA_ROOT:
        data = next(i.read(name) for i in imgs if any(n.lower() == name for n, *_ in i.dir()))
        out, _ = szdd(data)  # MS Setup leaves the header's last-char byte 0; SETUP.INF names the expanded files
        dst = name[:-4] + {"ex_": ".exe", "hl_": ".hlp", "tl_": ".tlx", "cl_": ".clx", "dl_": ".dll",
                           "sh_": ".sh"}[name[-3:]] if name.endswith("_") else name
        open(f"{STAGE}/EUDORA/{dst.upper()}", "wb").write(out)
    ini = open(f"{STAGE}/EUDORA/EUDORA.INI", encoding="latin1").read()
    open(f"{STAGE}/EUDORA/EUDORA.INI", "wb").write(crlf(EUDORA_SETTINGS + "\n" + ini))
    # mIRC: the archive is an installed tree whose MIRC.INI carries someone else's nick and address; use lab values
    shutil.copytree(f"{raw}/MIRC", f"{STAGE}/MIRC")
    ini = open(f"{STAGE}/MIRC/MIRC.INI", encoding="latin1").read().replace("\r\n", "\n")
    keep = [x.replace("network=GameSurge", "network=RetroNet") for x in ini.split("\n[")
            if not x.lstrip("[").lower().startswith(MIRC_DROP)]
    open(f"{STAGE}/MIRC/MIRC.INI", "wb").write(crlf(MIRC_LAB + "\n[" + "\n[".join(k.lstrip("[") for k in keep)))
    shutil.copytree(f"{raw}/WSFTP", f"{STAGE}/WSFTP")
    open(f"{STAGE}/WSFTP/WSLAB.INI", "wb").write(crlf(WSFTP_INI))
    open(f"{STAGE}/POST.BAT", "wb").write(crlf(POST_BAT))
    open(f"{STAGE}/PROXY.BAT", "wb").write(crlf(PROXY_BAT))
    open(f"{STAGE}/APPS.BAT", "wb").write(crlf(APPS_BAT))
    open(f"{STAGE}/APPS.INF", "wb").write(crlf(APPS_INF))
    shutil.rmtree(raw)
    subprocess.run(["hdiutil", "makehybrid", "-quiet", "-iso", "-joliet", "-default-volume-name", "RETROAPPS",
                    "-o", ISO, STAGE], check=True)
    print(f"{ISO}: {os.path.getsize(ISO) // 2**20} MiB")

# key steps recorded on win98-apps-proto (2026-12-09): (keys, emulated ms to let the next screen settle)
WSFTP_KEYS = [("\n", 4000),            # Welcome: Next
              ("\n", 4000),            # student/faculty? No (default)
              ("\n", 4000),            # US government employee? No (default)
              ("y", 4000),              # home, non-business use? Yes
              ("\n", 4000),            # licence: Yes (owner accepted, D24)
              ("\n", 4000),            # C:\WS_FTP
              ("Internet Apps\n", 8000),
              ("\n", 4000)]            # Finish (both boxes unticked)
NETSCAPE_KEYS = [("\n", 3000),                                   # New Profile Setup: Next
                 ("RetroNet Subscriber\tdialtest@retronet.test\n", 3000),
                 ("\n", 3000),                                   # profile name dialtest, default folder
                 ("\t\tmail.retronet.test\n", 3000),            # SMTP
                 ("\tmail.retronet.test\n", 3000),               # POP3 server (user name dialtest prefilled)
                 ("news.retronet.test\n", 15000),                # NNTP, Finish
                 ("\n", 15000),                                  # register as default browser: Yes
                 ("\n", 3000)]                                   # offline: "unable to locate home.netscape.com"

def install(m, ev, dry):
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "auto86"))
    import guest
    print(f"machine {m}; CD {ISO}; evidence {ev}")
    if dry:
        return
    if not os.path.exists(ISO):
        sys.exit(f"{ISO} missing: run stage first")
    cfg = open(f"{m}/86box.cfg").read()
    cfg = "\n".join(f"cdrom_01_image_path = {ISO}" if l.startswith("cdrom_01_image_path") else l for l in cfg.split("\n"))
    open(f"{m}/86box.cfg", "w").write(cfg)
    g = guest.Guest.launch(m, ev, copied="--copied" in sys.argv)
    a = g.a
    def keys(seq, tag):
        for i, (k, ms) in enumerate(seq):
            a.type(k); a.cmd(f"step {ms}"); g.shot(f"{tag}-{i:02d}")
    def wait(marker, ms):
        if not g.wait_com1(marker, ms):
            g.shot("stuck"); raise SystemExit(f"no {marker} on COM1 within {ms} ms; see stuck.png")
    try:
        g.boot(90000)
        a.press("alt", "f4"); a.cmd("step 2000")                      # Welcome to Windows 98
        g.run("D:\\APPS.BAT"); wait("RETRO-APPS-COPIED", 600000); g.shot("apps-copied")
        for _ in range(2):                     # the Netscape Communicator and Utilities folders setup leaves open
            a.press("alt", "f4"); a.cmd("step 2000")
        a.press("esc"); a.cmd("step 1000")      # Shut Down dialog, if the desktop had focus
        g.shot("before-wsftp")
        g.run("D:\\WSFTP\\WS_FTP16.EXE"); a.cmd("step 30000"); g.shot("wsftp-welcome")
        keys(WSFTP_KEYS, "wsftp")
        g.run("C:\\PROGRA~1\\NETSCAPE\\COMMUN~1\\PROGRAM\\NETSCAPE.EXE"); a.cmd("step 15000"); g.shot("ns-wizard")
        keys(NETSCAPE_KEYS, "ns")
        a.press("alt", "f4"); a.cmd("step 8000")                       # Netscape writes prefs.js on exit
        g.run("D:\\POST.BAT"); wait("RETRO-APPS-DONE", 300000); g.shot("done")
        for _ in range(5):                     # POST window + folders the installers opened (they reopen at logon);
            # a spare Alt+F4 on the desktop opens Shut Down, the next closes it, Esc covers an odd count
            a.press("alt", "f4"); a.cmd("step 2000")
        a.press("esc"); a.cmd("step 1000")
        out = g.com1().decode("latin1")
        open(f"{ev}/com1.txt", "w").write(out)
        ok = out.count("APP-OK")
        print(f"{ok}/4 apps present; homepage {'set' if 'www.retronet.test' in out else 'MISSING'}")
        g.shutdown()
        if ok != 4 or "www.retronet.test" not in out:
            raise SystemExit("install check failed; see com1.txt")
    except BaseException:
        g.close(); raise

def self_test():
    # SZDD of b"ABCABCABC": literals A B C, then a back-reference to window offset 4080 (start), length 6
    body = bytes([0b0111, ord("A"), ord("B"), ord("C"), 4080 & 0xFF, ((4080 >> 4) & 0xF0) | (6 - 3)])
    data = b"SZDD\x88\xf0\x27\x33A" + b"x" + struct.pack("<I", 9) + body
    assert szdd(data) == (b"ABCABCABC", "x"), szdd(data)
    assert szdd(b"plain") == (b"plain", None)
    print("win98-apps self-test passed")

def main():
    dry = "--dry-run" in sys.argv
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if "--self-test" in sys.argv:
        return self_test()
    if args == ["stage"]:
        return stage(dry)
    if len(args) == 3 and args[0] == "install":
        return install(os.path.abspath(args[1]), os.path.abspath(args[2]), dry)
    sys.exit(__doc__)

if __name__ == "__main__":
    main()

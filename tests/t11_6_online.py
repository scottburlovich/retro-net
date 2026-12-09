#!/usr/bin/env python3
"""T11-6 online: the period apps on win98-apps over a real dial-up call (Phase 11.6).
Usage: t11_6_online.py <machine-dir> <evidence-dir>
The guest runs unheld (normal speed, wall-clock timers) for the whole call, so pppd's LCP echo always gets answers.
Dials RetroNet (saved password), then: Netscape loads the portal, mIRC joins irc.retronet.test, Eudora sends itself
a message and fetches it by POP3, WS_FTP logs in to ftp.retronet.test. The service password comes from
local/secrets/services-users and is never printed. Screenshots per step; the server-side checks are in the runbook."""
import os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools", "auto86"))
import guest

def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    m, ev = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
    pw = dict(l.strip().split(":", 1) for l in open(f"{guest.REPO}/local/secrets/services-users") if ":" in l)["dialtest"]
    g = guest.Guest.launch(m, ev, hold=False)
    a = g.a
    wait = time.sleep
    def run(cmd, secs):
        a.press("win", "r"); wait(2); a.type(cmd + "\n"); wait(secs)
    try:
        wait(90); g.shot("01-desktop")
        a.press("alt", "f4"); wait(2)                                   # Welcome to Windows 98
        run("RUNDLL32 RNAUI.DLL,RnaDial RetroNet", 4); g.shot("02-dial")
        a.type("\n"); wait(50); g.shot("03-online")
        run("C:\\PROGRA~1\\NETSCAPE\\COMMUN~1\\PROGRAM\\NETSCAPE.EXE", 40); g.shot("04-netscape")
        a.press("alt", "f4"); wait(4)
        run("C:\\MIRC\\MIRC.EXE", 25); g.shot("05-mirc")
        a.press("alt", "f4"); wait(4)
        run("C:\\EUDORA\\EUDORA.EXE", 8)
        a.press("ctrl", "n"); wait(3)
        a.type("dialtest@retronet.test\tT11-6 Eudora over dial-up\t\t\t\tSent by tests/t11_6_online.py\n")
        a.press("ctrl", "e"); wait(15)                                  # send now (SMTP)
        a.press("ctrl", "m"); wait(5); a.type(pw + "\n"); wait(20); g.shot("06-eudora")
        a.type("\n"); wait(2); a.press("alt", "f4"); wait(2); a.press("alt", "f4"); wait(4)
        run("C:\\WS_FTP\\WS_FTP.EXE", 8)
        a.press("alt", "u"); a.press("tab"); a.type(pw + "\n"); wait(25); g.shot("07-wsftp")
        a.press("alt", "x"); wait(4)
        run("RUNDLL32 USER.EXE,ExitWindows", 40)
    finally:
        g.close()

if __name__ == "__main__":
    main()

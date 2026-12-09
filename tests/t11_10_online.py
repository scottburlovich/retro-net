#!/usr/bin/env python3
"""T11-10 online: Netscape 4.03 on win98-apps browses the RetroNet Web Cache over a real dial-up call (Phase 11.10).
Usage: t11_10_online.py <machine-dir> <evidence-dir> [url ...]
Unheld guest (normal speed). D:\\PROXY.BAT (RETROAPPS CD) sets the proxy cache.retronet.test:8080 before Netscape
starts, then each URL is opened in a fresh Netscape and screenshotted. Default URLs: the lab portal (passes through
the proxy), two archived sites, the cache index and a site that was never harvested (expects the not-cached page)."""
import os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools", "auto86"))
import guest

URLS = ["http://www.retronet.test/", "http://www.yahoo.com/", "http://www.cnn.com/",
        "http://cache.retronet.test/", "http://www.google.com/"]
NS = "C:\\PROGRA~1\\NETSCAPE\\COMMUN~1\\PROGRAM\\NETSCAPE.EXE"

def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    m, ev = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
    urls = sys.argv[3:] or URLS
    g = guest.Guest.launch(m, ev, hold=False)
    a, wait = g.a, time.sleep
    def run(cmd, secs):
        a.press("win", "r"); wait(2); a.type(cmd + "\n"); wait(secs)
    try:
        wait(90); a.press("alt", "f4"); wait(2)                         # Welcome to Windows 98
        run("D:\\PROXY.BAT", 8)
        run("RUNDLL32 RNAUI.DLL,RnaDial RetroNet", 4); a.type("\n"); wait(50); g.shot("01-online")
        for i, u in enumerate(urls, 2):
            run(f"{NS} {u}", 45); g.shot(f"{i:02d}-{u.split('/')[2]}")
            a.press("alt", "f4"); wait(6)
        run("RUNDLL32 USER.EXE,ExitWindows", 40)
    finally:
        g.close()

if __name__ == "__main__":
    main()

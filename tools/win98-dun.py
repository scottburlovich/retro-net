#!/usr/bin/env python3
"""Save the PPP password in a Win98 machine's RetroNet connectoid and dial once (Phase 8, E8-4 / T8-05).
Usage: win98-dun.py [--dry-run] [--copied] [--saved] <machine-dir> <evidence-dir>
  Password from local/secrets/ppp.env (PPP_PASS; never printed). Opens RnaDial for "RetroNet", types the
  password, ticks "Save password" (Alt+S), connects, waits, screenshots, hangs up by shutting Windows down.
  Check the NAS log for CHAP success and the pool address (labctl / ssh retrolab journalctl).
  Expects a win98-build.py machine (first logon done, TAPI location from TAPI.REG). Run once per machine:
  Alt+S toggles, so a second run would untick "Save password"; --saved: the password is already saved; just Connect (no typing)."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "auto86"))
import guest

def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 2:
        sys.exit(__doc__)
    m, ev = os.path.abspath(args[0]), os.path.abspath(args[1])
    print(f"machine {m}; evidence {ev}; dial RetroNet with the password from local/secrets/ppp.env")
    if "--dry-run" in sys.argv:
        return
    env = dict(l.strip().split("=", 1) for l in open(f"{guest.REPO}/local/secrets/ppp.env") if "=" in l)
    pw = env["PPP_PASS"].strip("'\"")
    g = guest.Guest.launch(m, ev, copied="--copied" in sys.argv)
    try:
        g.boot(90000)
        g.a.cmd("ff off")  # dial in real time: the modem and pppd run on wall-clock timers
        g.a.press("esc"); g.a.cmd("step 1500")  # Welcome to Windows 98 (focus is on it after logon)
        g.run("RUNDLL32 RNAUI.DLL,RnaDial RetroNet"); g.a.cmd("step 3000"); g.shot("dial-dialog")
        if "--saved" not in sys.argv:
            g.a.type(pw); g.a.press("alt", "s"); g.a.cmd("step 500"); g.shot("dial-filled")
        g.a.type("\n")
        g.hold(float(os.environ.get("DUN_HOLD", 45))); g.shot("connected")  # wall-clock seconds online
        g.shutdown()
    except BaseException:
        g.close(); raise

if __name__ == "__main__":
    main()

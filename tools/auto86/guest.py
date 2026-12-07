"""Win98 guest helpers on top of auto86 (Phase 8). A machine runs under the fail-closed launcher with
--automation; COM1 = automation is the guest->host channel (batch files ECHO/COPY to COM1).
  g = Guest.launch(machine_dir, evidence_dir, copied=True)   # clone-safe start, held
  g.boot(); g.run("REGEDIT /E C:\\RN.REG HKEY_CURRENT_USER\\RemoteAccess"); data = g.com1(); g.shutdown()"""
import os, subprocess, time
import auto86

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
LAB = os.path.expanduser("~/RetroLab")
APP = f"{LAB}/apps/86Box-local-auto/86Box.app/Contents/MacOS/86Box"

def ensure_com1_automation(machine):
    cfg = os.path.join(machine, "86box.cfg")
    text = open(cfg).read()
    if "serial1_device = automation" not in text:
        if "[Ports (COM & LPT)]" in text:
            text = text.replace("[Ports (COM & LPT)]", "[Ports (COM & LPT)]\nserial1_device = automation", 1)
        else:
            text += "\n[Ports (COM & LPT)]\nserial1_device = automation\n"
        open(cfg, "w").write(text)

class Guest:
    def __init__(self, a, proc, ev):
        self.a, self.proc, self.ev, self.pos = a, proc, ev, 0

    @classmethod
    def launch(cls, machine, ev, copied=False, hold=True):
        os.makedirs(ev, exist_ok=True)
        ensure_com1_automation(machine)
        args = ["bash", f"{REPO}/infrastructure/host/run-86box.sh", "--automation"] + (["--hold"] if hold else []) \
            + (["--copied"] if copied else []) + [machine]
        proc = subprocess.Popen(args, stdout=open(f"{ev}/launch.log", "a"), stderr=subprocess.STDOUT,
                                env={**os.environ, "RETRO_86BOX": APP})
        a = auto86.wait_socket(os.path.join(LAB, "run", os.path.basename(machine) + ".sock"), 60)
        a.s.settimeout(7200)
        return cls(a, proc, ev)

    def shot(self, name):
        self.a.cmd(f"screenshot {self.ev}/{name}.png")

    def boot(self, ms=100000):
        self.a.cmd("ff on"); self.a.cmd(f"step {ms}"); self.shot("desktop")

    def hold(self, secs):
        """Keep the guest running for secs of wall-clock time: a held machine only runs inside step, which can
        outpace real time even with ff off, and modem/pppd/TCP timers on the other end are wall-clock."""
        t = time.time() + secs
        while time.time() < t:
            self.a.cmd("step 250")

    def run(self, command, settle_ms=1500):
        """Start -> Run, type the command, Enter."""
        self.a.press("win", "r"); self.a.cmd(f"step {settle_ms}")
        self.a.type(command + "\n")

    def wait_com1(self, text, ms):
        r = self.a.wait_serial(1, text, ms, self.pos)
        return bool(r.get("matched"))

    def com1(self, frm=0):
        return bytes.fromhex(self.a.cmd(f"serial read 1 {frm}")["data"])

    def shutdown(self, ms=40000):
        self.run("RUNDLL32 USER.EXE,ExitWindows")
        try:  # Win98 powers the machine off; the socket closes
            self.a.cmd(f"step {ms}"); self.a.cmd("quit")
        except (ValueError, OSError):
            pass
        self.proc.wait(60)

    def close(self):
        """Power off on error paths: a held 86Box left behind keeps the disk image open."""
        try:
            self.a.cmd("quit")
        except (ValueError, OSError):
            pass
        try:
            self.proc.wait(20)
        except Exception:
            self.proc.kill(); self.proc.wait(10)

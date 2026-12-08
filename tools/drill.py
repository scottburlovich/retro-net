#!/usr/bin/env python3
"""Outage drills ("game days", Phase 11.8): break one thing, check that the NOC's Nagios raises a HARD alert and that
subscribers feel it, fix it, check that everything recovers. Run from the repo root (labctl drill NAME does this):
  tools/drill.py NAME|all EVIDENCE_DIR [--dry-run]      NAME: r1 dns www radius modems
Pass: HARD alert within ALERT s of the break; scripted subscriber t4c2 sees the outage; Nagios back to OK and the
subscriber served again within RECOVER s of the fix. Uses tests/t10.py's helpers (GNS3 API, Nagios status.dat).
The full-modem-bank drill holds lines with scripted clients 1, 3, 4, 5 and calls a fifth time with client 6.
--dry-run prints the plan and changes nothing. Inverse of a drill = its own fix step; if a run dies midway, start the
stopped node in GNS3 (labctl topology up does) and run `labctl test t4` cleanup."""
import json, os, subprocess, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tests"))
import t10
from t10 import nas, noc, LIB, call, hangup

ALERT, RECOVER = 180, 300
HTTP = "ip netns exec t4c2 busybox wget -q -T 5 -O - http://10.65.0.80/ 2>/dev/null | grep -q '<TITLE>RetroNet' && echo 1"
DNS = "ip netns exec t4c2 busybox nslookup www.retronet.test 10.65.0.53 2>/dev/null | grep -q 'Address.*10.65.0.80' && echo 1"
CDR = "tail -1 /var/log/retro-isp/cdr.log"

def status():
    """{(host, service or None): (state, hard)} for services and hosts."""
    import re
    out, text = {}, noc("cat /var/lib/nagios4/status.dat")
    for kind, blk in re.findall(r"(hoststatus|servicestatus) \{(.*?)\}", text, re.S):
        f = dict(re.findall(r"^\s*(\w+)=(.*)$", blk, re.M))
        key = (f["host_name"], f.get("service_description") if kind == "servicestatus" else None)
        out[key] = (int(f["current_state"]), f["state_type"] == "1")
    return out

def node(name, action):
    b, pid, nodes = t10.gns3()
    b.api("POST", f"/projects/{pid}/nodes/{nodes[name]}/{action}", {})

def probe_call():
    """A fresh scripted call on client 6: the CDR outcome (auth_fail while RADIUS is down)."""
    nas(LIB + 'client_up 6 "" </dev/null >/dev/null 2>&1; wait_ip 6 40 >/dev/null; sleep 2; client_down 6; sleep 2')
    return json.loads(nas(CDR) or "{}").get("outcome")

def hold(on):
    if on:
        for i in (1, 3, 4, 5):
            call(i)
    else:
        hangup(1, 3, 4, 5)

# name: (break, fix, nagios key, alert state, subscriber check -> True when served, description)
DRILLS = {
    "r1": (lambda: node("R1", "stop"), lambda: node("R1", "start"), ("r1", None), 1,
           lambda: nas(HTTP) == "1", "R1 stopped: host r1 DOWN; the ISP LAN is cut off"),
    "dns": (lambda: node("DNS", "stop"), lambda: node("DNS", "start"), ("dns", "DNS"), 2,
            lambda: nas(DNS) == "1", "DNS stopped: dns/DNS CRITICAL; lookups fail"),
    "www": (lambda: node("WWW", "stop"), lambda: node("WWW", "start"), ("www", "HTTP"), 2,
            lambda: nas(HTTP) == "1", "WWW stopped: www/HTTP CRITICAL; the home page fails"),
    "radius": (lambda: node("AAA", "stop"), lambda: node("AAA", "start"), ("aaa", "RADIUS"), 2,
               lambda: probe_call() == "connected", "AAA stopped: aaa/RADIUS CRITICAL; new calls fail auth"),
    "modems": (lambda: hold(True), lambda: hold(False), ("nas", "Modem lines"), 1,
               lambda: probe_call() == "connected", "4 lines held: nas/Modem lines WARNING; a 5th call is busy"),
}

def wait(pred, secs, step=5):
    t0 = time.time()
    while time.time() - t0 < secs:
        if pred():
            return round(time.time() - t0)
        time.sleep(step)
    return None

def drill(name, ev):
    brk, fix, key, want, served, desc = DRILLS[name]
    rec = {"drill": name, "what": desc, "start": time.strftime("%FT%TZ", time.gmtime())}
    def log(msg):
        print(f"  {name}: {msg}", flush=True)
        with open(f"{ev}/drill-{name}.txt", "a") as f:
            f.write(msg + "\n")
    rec["baseline_ok"] = wait(lambda: status().get(key, (9,))[0] == 0, 300) is not None
    if name != "radius" and name != "modems":
        call(2)  # the subscriber who feels it
    rec["baseline_served"] = served()
    log(f"baseline: nagios {key} OK={rec['baseline_ok']}, served={rec['baseline_served']}")
    t0 = time.time(); brk()
    rec["alert_s"] = wait(lambda: status()[key][0] >= want and status()[key][1], ALERT)
    rec["outage_seen"] = not served()
    if name == "radius":
        rec["outage_cdr"] = nas(CDR)
    if name == "modems":
        rec["outage_cdr"] = nas(CDR)  # probe_call above: the 5th call
        rec["outage_seen"] = '"outcome": "busy"' in rec["outage_cdr"]
    log(f"break: HARD {status()[key]} after {rec['alert_s']}s (want <= {ALERT}); outage seen by subscriber: {rec['outage_seen']}")
    fix(); t1 = time.time()
    rec["recover_s"] = wait(lambda: status()[key][0] == 0, RECOVER)
    rec["served_s"] = wait(served, RECOVER - (time.time() - t1))
    mail = noc(f"grep -c '^Subject: .*{key[0]}' /var/mail/noc")
    log(f"fix: nagios OK after {rec['recover_s']}s, subscriber served after {rec['served_s']}s; /var/mail/noc lines for {key[0]}: {mail}")
    hangup(2)
    rec["passed"] = bool(rec["baseline_ok"] and rec["baseline_served"] and rec["alert_s"] is not None
                         and rec["outage_seen"] and rec["recover_s"] is not None and rec["served_s"] is not None)
    with open(f"{ev}/drills.jsonl", "a") as f:
        f.write(json.dumps(rec) + "\n")
    print(f"T11-8-{name}: {'PASS' if rec['passed'] else 'FAIL'} alert {rec['alert_s']}s, Nagios OK {rec['recover_s']}s and "
          f"served {rec['served_s']}s after the fix; {desc}", flush=True)
    return rec["passed"]

def main():
    if len(sys.argv) < 3 or (sys.argv[1] not in DRILLS and sys.argv[1] != "all"):
        sys.exit(__doc__)
    names = list(DRILLS) if sys.argv[1] == "all" else [sys.argv[1]]
    if "--dry-run" in sys.argv:
        for n in names:
            print(f"would drill {n}: {DRILLS[n][5]}; alert <= {ALERT}s, recover <= {RECOVER}s")
        return
    ev = sys.argv[2]; os.makedirs(ev, exist_ok=True)
    subprocess.run(["scp", "-F", "local/ssh_config", "-q", "tests/t4_lines.sh", "retrolab:/tmp/t4_lines.sh"], check=True)
    nas(LIB + "cleanup")
    ok = [drill(n, ev) for n in names]
    sys.exit(0 if all(ok) else 1)

if __name__ == "__main__":
    main()

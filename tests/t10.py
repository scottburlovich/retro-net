#!/usr/bin/env python3
"""Phase 10 tests T10-01..10 (docs/phase-10-approval.md), driven from the host. Run from the repo root:
  tests/t10.py EVIDENCE_DIR [T10-01 T10-04 ...]      (default: all, in order)
Scripted PPP clients (tests/t4_lines.sh library, netns t4cN on the NAS) stand in for subscribers; Win98 isn't used.
T10-04's test customer password: local/secrets/t10-customer.pass (created if missing; never printed)."""
import importlib.util, os, re, secrets, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import t10_web

SSH = ["ssh", "-F", "local/ssh_config", "-o", "BatchMode=yes"]
LIB = "T4_LIB=1 . /tmp/t4_lines.sh; "
CUST = os.environ.get("T10_CUST", "pat99")  # a fresh name proves T10-04 from scratch
results = {}

def sh(host, script, timeout=900):
    r = subprocess.run(SSH + [host, "sudo bash -s"], input=script, text=True, capture_output=True, timeout=timeout)
    return r.stdout.strip()

def nas(script, timeout=900): return sh("retrolab", script, timeout)
def noc(script, timeout=900): return sh("noc", script, timeout)

def log(ev, name, text):
    with open(f"{ev}/{name}", "a") as f:
        f.write(text.rstrip() + "\n")

def res(ev, tid, ok, msg):
    results[tid] = ("passed" if ok else "failed", msg)
    line = f"{tid}: {'PASS' if ok else 'FAIL'} {msg}"
    print(line, flush=True); log(ev, "SUMMARY.txt", line)

def gns3():
    spec = importlib.util.spec_from_file_location("b", "isp/gns3/build-isp1.py"); b = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(b)
    pid = b.find_project()["project_id"]
    return b, pid, {n["name"]: n["node_id"] for n in b.api("GET", f"/projects/{pid}/nodes")}

def nagios():
    """{(host, service): (state, hard)} from status.dat."""
    out = {}
    for blk in re.findall(r"servicestatus \{(.*?)\}", noc("cat /var/lib/nagios4/status.dat"), re.S):
        f = dict(re.findall(r"^\s*(\w+)=(.*)$", blk, re.M))
        out[(f["host_name"], f["service_description"])] = (int(f["current_state"]), f["state_type"] == "1")
    return out

# scripted clients run with nodefaultroute: send the ISP and NOC prefixes into the call, like a dial-up default route would
ROUTES = "for r in 10.65.0.0/16 10.99.0.0/24; do ip -n t4c%s route add $r dev ppp0; done"

def call(i, extra="", wait=90):
    # client_up's background socat/pppd must not hold the ssh session's stdout open
    return nas(LIB + f'client_up {i} "{extra}" </dev/null >/dev/null 2>&1; wait_ip {i} {wait} && {ROUTES % i}')

def hangup(*idx):
    nas(LIB + "".join(f"client_down {i}; " for i in idx) + "sleep 3")

def t01(ev):
    deadline = time.time() + 600
    while time.time() < deadline:
        st = nagios(); bad = {k: v for k, v in st.items() if v[0] != 0}
        if st and not bad: break
        time.sleep(15)
    log(ev, "T10-01.txt", f"steady state: {len(st)} services, not OK: {bad}")
    if bad:
        return res(ev, "T10-01", False, f"not all OK after 10 min: {sorted(bad)}")
    b, pid, nodes = gns3()
    b.api("POST", f"/projects/{pid}/nodes/{nodes['WWW']}/stop", {}); t0 = time.time()
    crit = hard = None
    while time.time() - t0 < 300 and hard is None:
        s = nagios()[("www", "HTTP")]
        if s[0] == 2 and crit is None: crit = time.time() - t0
        if s[0] == 2 and s[1]: hard = time.time() - t0
        time.sleep(5)
    b.api("POST", f"/projects/{pid}/nodes/{nodes['WWW']}/start", {}); t1 = time.time(); rec = None
    while time.time() - t1 < 300 and rec is None:
        if nagios()[("www", "HTTP")][0] == 0: rec = time.time() - t1
        time.sleep(5)
    mbox = noc("grep -cE '^Subject: .*(host www |www/HTTP)' /var/mail/noc")  # host DOWN suppresses its service alerts
    log(ev, "T10-01.txt", f"WWW stopped: CRITICAL after {crit}s, HARD after {hard}s; started: OK after {rec}s; mailbox alerts {mbox}")
    ok = crit is not None and crit <= 120 and hard is not None and rec is not None
    res(ev, "T10-01", ok, f"{len(st)} services OK; HTTP CRITICAL {crit and int(crit)}s (HARD {hard and int(hard)}s) after WWW stop, "
                          f"OK {rec and int(rec)}s after start; /var/mail/noc alerts={mbox}")

def t02(ev):
    load = " ".join(f"(while [ -e /run/t4/hold ]; do ip netns exec t4c{i} busybox wget -q -O /dev/null "
                    f"http://10.65.0.80/ 2>/dev/null; done) </dev/null >/dev/null 2>&1 &" for i in range(1, 5))
    up = "; ".join(f"wait_ip {i} 90 && {ROUTES % i}" for i in range(1, 5))
    out = nas(LIB + "touch /run/t4/hold; for i in 1 2 3 4; do client_up $i '' </dev/null >/dev/null 2>&1; done; "
              + up + "; " + load + " sleep 2; echo held=$(leases_held)")
    log(ev, "T10-02.txt", out)
    time.sleep(660)  # two 5-minute MRTG polls with all four lines up
    nas("rm -f /run/t4/hold; sleep 3; " + LIB + "cleanup")
    lines = noc("tail -n +2 /var/www/mrtg/lines.log | head -4"); ppp = noc("tail -n +2 /var/www/mrtg/ppp.log | head -4")
    log(ev, "T10-02.txt", f"lines.log:\n{lines}\nppp.log:\n{ppp}")
    peak = max((int(l.split()[1]) for l in lines.splitlines() if l.split()), default=0)
    traffic = max((int(l.split()[1]) + int(l.split()[2]) for l in ppp.splitlines() if l.split()), default=0)
    res(ev, "T10-02", peak >= 4 and traffic > 0, f"MRTG lines-in-use peak {peak}, subscriber traffic {traffic} B/s in the last samples")

def t03(ev):
    mark = time.time()
    ip = call(1)
    deadline = time.time() + 10; found = ""
    while time.time() < deadline:
        found = noc(f"grep -E 'retro-lease|CHAP|chap' /var/log/retro/net.log | awk '$1 >= \"{time.strftime('%Y-%m-%dT%H:%M:%S', time.gmtime(mark))}\"'")
        if "retro-lease" in found and re.search("chap", found, re.I): break
        time.sleep(1)
    waited = time.time() - mark
    hangup(1)
    log(ev, "T10-03.txt", f"call ip={ip}\n{found}")
    ok = ip.startswith("10.64.1.") and "retro-lease" in found and re.search("chap", found, re.I) is not None
    res(ev, "T10-03", ok, f"CHAP + retro-lease lines on noc {int(waited)}s after dialling (ip {ip})")

def t04(ev):
    pf = "local/secrets/t10-customer.pass"
    if not os.path.exists(pf):
        fd = os.open(pf, os.O_WRONLY | os.O_CREAT, 0o600); os.write(fd, (secrets.token_hex(6) + "\n").encode()); os.close(fd)
    pw = open(pf).read().strip()
    c = t10_web.Noc()
    if not c.account_id(CUST):
        r = subprocess.run([sys.executable, "tests/t10_web.py", "add-customer", "Pat Example", "312-555-0199", CUST, "hobbyist"],
                           input=pw + "\n", text=True, capture_output=True)
        log(ev, "T10-04.txt", r.stdout + r.stderr)
    ip = call(1, f"user {CUST} password {pw}")
    probe = nas(f"""ip netns exec t4c1 python3 - <<'EOF'
import poplib, smtplib, time, urllib.request
s = smtplib.SMTP("10.65.0.25", 25, timeout=10)
s.sendmail("support@retronet.test", ["{CUST}@retronet.test"], "Subject: T10-04 welcome\\n\\nHello from the NOC test.\\n")
s.quit(); time.sleep(3)
p = poplib.POP3("10.65.0.25", 110, timeout=10); p.user("{CUST}"); p.pass_("{pw}")
n = len(p.list()[1]); body = b"\\n".join(p.retr(n)[1]).decode() if n else ""; p.quit()
print("pop3 messages", n, "welcome" if "T10-04 welcome" in body else "missing")
for _ in range(15):
    try:
        page = urllib.request.urlopen("http://10.65.0.80/~{CUST}/", timeout=5).read().decode()
        print("web", "ok" if "{CUST}" in page else "other"); break
    except Exception as e:
        time.sleep(6)
else:
    print("web none")
EOF""")
    hangup(1)
    log(ev, "T10-04.txt", f"dial ip={ip}\n{probe.replace(pw, '<pw>')}")
    ok = ip.startswith("10.64.1.") and "welcome" in probe and "web ok" in probe
    res(ev, "T10-04", ok, f"customer {CUST} added in the web app; dial-in {ip or 'failed'}; {probe.replace(pw, '<pw>')}".replace("\n", "; "))

def t05(ev):
    pw = open("local/secrets/t10-customer.pass").read().strip()
    w = ["python3", "tests/t10_web.py"]
    subprocess.run(w + ["set-active", CUST, "0"], capture_output=True)
    rejected = call(1, f"user {CUST} password {pw}", 30); hangup(1)
    subprocess.run(w + ["set-active", CUST, "1"], capture_output=True)
    ip = call(1, f"user {CUST} password {pw}")
    before = nas(LIB + "leases_held")
    k = subprocess.run(w + ["kick", CUST], capture_output=True, text=True).stdout
    time.sleep(8)
    after = nas(LIB + "echo $(leases_held) $(nas_pppd) $(client_ip 1)"); hangup(1)
    log(ev, "T10-05.txt", f"disabled dial ip='{rejected}'\nenabled dial ip={ip} leases={before}\n{k}\nafter kick: leases pppd client_ip = {after}")
    ok = rejected == "" and ip.startswith("10.64.1.") and before == "1" and after.split()[:2] == ["0", "0"] and "kicked 1" in k
    res(ev, "T10-05", ok, f"disabled: no address; re-enabled: {ip}; kick ({k.strip().splitlines()[0] if k.strip() else '?'}) "
                          f"-> leases/pppd {after}")

def t06(ev):
    out = nas(LIB + "for i in 1 2 3 4; do client_up $i '' </dev/null >/dev/null 2>&1; done; for i in 1 2 3 4; do wait_ip $i 90; done | tr '\\n' ' '; "
                    "sleep 5; echo; echo leases=$(leases_held) pppd=$(nas_pppd)")
    time.sleep(5)
    page = t10_web.Noc().get("/online/")[1]
    rows = re.findall(r"<tr( class=\"bad\")?><td>(t4c\d)</td><td>(10\.64\.1\.\d+)</td>", page)
    hangup(1, 2, 3, 4)
    log(ev, "T10-06.txt", out + "\n" + "\n".join(f"{u} {ip} {'MISMATCH' if b else 'agree'}" for b, u, ip in rows))
    # each call runs two NAS pppd processes (charshunt), so 4 calls = 8
    ok = len(rows) == 4 and not any(b for b, _, _ in rows) and "lease held, no open" not in page and "leases=4" in out and "pppd=8" in out
    res(ev, "T10-06", ok, f"{len(rows)} online rows, mismatches {sum(1 for b, _, _ in rows if b)}; NAS {out.splitlines()[-1]}")

def t07(ev):
    m = time.strftime("%Y-%m")
    page = t10_web.Noc().get(f"/billing/?month={m}")[1]
    got = {u: h for u, h in re.findall(r"<tr><td>([a-z0-9]+)</td><td>[^<]*</td><td class=\"num\">\d+</td><td class=\"num\">([\d.]+)</td>", page)}
    db = noc(f"PGPASSWORD=$(sed -n 's/^DB_PASS=//p' /etc/retro-noc/radius.env) psql -h 10.65.1.54 -U radius -d radius -Atc "
             f"\"SELECT username, round(sum(acctsessiontime)/3600.0, 2) FROM radacct WHERE date_trunc('month', acctstarttime) = '{m}-01' GROUP BY 1 ORDER BY 1\"")
    want = dict(l.split("|") for l in db.splitlines() if "|" in l)
    who = CUST if CUST in want else next(iter(want), CUST)
    inv = t10_web.Noc().get(f"/billing/{who}/{m}/")
    log(ev, "T10-07.txt", f"page: {got}\ndb: {want}\ninvoice HTTP {inv[0]}, total due shown: {'Total due' in inv[1]}")
    ok = want and all(abs(float(got.get(u, -1)) - float(h)) < 0.01 for u, h in want.items()) and inv[0] == 200 and "Total due" in inv[1]
    res(ev, "T10-07", bool(ok), f"{len(want)} users: page hours == sum(radacct.acctsessiontime); invoice for {who} renders")

def t08(ev):
    r1 = "docker exec $(docker ps -q --filter name='^GNS3\\.R1\\.') vtysh"
    noc("systemctl start retro-backup")
    nas(f"{r1} -c 'conf t' -c 'interface eth1' -c 'description ISP1 service LAN (SW1) T10-08 change'")
    out = noc("systemctl start retro-backup; cd /var/lib/retro-backup/configs && git log --oneline -1 && git show HEAD -- routers/R1.conf | grep '^[-+] '")
    nas(f"{r1} -c 'conf t' -c 'interface eth1' -c 'description ISP1 service LAN (SW1)'"); noc("systemctl start retro-backup")
    log(ev, "T10-08.txt", out)
    res(ev, "T10-08", "+ description ISP1 service LAN (SW1) T10-08 change" in out, "R1 interface description change shows as a git diff in the backup repo (reverted after)")

def t09(ev):
    before = nas("nft list ruleset | grep -E '10.99.0.0/24 counter|10.65.1.0/24 counter' | grep -o 'packets [0-9]*'")
    ip = call(1)
    out = nas("""for t in 10.99.0.30:80 10.99.0.30:22 10.99.0.10:22 10.65.1.54:5432 10.65.1.12:1812; do
  ip netns exec t4c1 timeout 4 bash -c "exec 3<>/dev/tcp/${t%:*}/${t#*:}" 2>/dev/null && echo "$t OPEN" || echo "$t blocked"; done
ip netns exec t4c1 ping -c1 -W2 10.99.0.30 >/dev/null && echo "ping 10.99.0.30 OPEN" || echo "ping 10.99.0.30 blocked"
ip netns exec t4c1 ping -c1 -W2 10.65.1.12 >/dev/null && echo "ping 10.65.1.12 OPEN" || echo "ping 10.65.1.12 blocked"
ip netns exec t4c1 timeout 4 bash -c 'exec 3<>/dev/tcp/10.65.0.80/80' && echo "control 10.65.0.80:80 reachable" """)
    after = nas("nft list ruleset | grep -E '10.99.0.0/24 counter|10.65.1.0/24 counter' | grep -o 'packets [0-9]*'")
    hangup(1)
    log(ev, "T10-09.txt", f"client {ip}\n{out}\ndrop counters before: {before.split()} after: {after.split()}")
    ok = ip.startswith("10.64.1.") and "OPEN" not in out and "control 10.65.0.80:80 reachable" in out and after != before
    res(ev, "T10-09", ok, f"from {ip}: NOC LAN and backend blocked (drop counters {before.split()[1::2]} -> {after.split()[1::2]}), service LAN reachable")

def t10(ev):
    ip = call(2)
    nas("end=$(($(date +%s)+90)); while [ $(date +%s) -lt $end ]; do ip netns exec t4c2 busybox wget -q -O /dev/null http://10.65.0.80/ 2>/dev/null; done")
    hangup(2)
    time.sleep(150)  # softflowd maxlife 60 s + nfcapd 60 s rotation
    page = t10_web.Noc().get("/flows/?minutes=10")[1]
    pre = re.search(r'<pre id="down"[^>]*>(.*?)</pre>', page, re.S).group(1).strip()
    top = (re.findall(r"\b10\.64\.1\.\d+\b", pre) or ["?"])[0]
    log(ev, "T10-10.txt", f"client {ip}\n{pre}")
    res(ev, "T10-10", top == ip and ip != "", f"top talker on /flows/ is {top} (subscriber {ip})")

TESTS = {"T10-01": t01, "T10-02": t02, "T10-03": t03, "T10-04": t04, "T10-05": t05, "T10-06": t06,
         "T10-07": t07, "T10-08": t08, "T10-09": t09, "T10-10": t10}

if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    ev = os.path.abspath(sys.argv[1]); os.makedirs(ev, exist_ok=True)
    subprocess.run(["scp", "-F", "local/ssh_config", "-q", "tests/t4_lines.sh", "retrolab:/tmp/t4_lines.sh"], check=True)
    for tid in sys.argv[2:] or list(TESTS):
        try:
            TESTS[tid](ev)
        except Exception as e:  # one broken test must not hide the others
            res(ev, tid, False, f"error: {e!r}")
    sys.exit(0 if all(v[0] == "passed" for v in results.values()) else 1)

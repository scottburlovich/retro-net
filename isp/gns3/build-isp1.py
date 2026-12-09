#!/usr/bin/env python3
"""Build, extend or delete the lab's GNS3 project "isp1" through the GNS3 2.2 API on 127.0.0.1:3080 (brief §2.1, §6).

  [Cloud br-isp1-up] -- eth0 [R1 FRR] eth1 -- [SW1] -- DNS .53, WWW+FTP .80, MAIL .25, NEWS .119, IRC .66, SHELL .23, CACHE .8 (10.65.0.0/24)
                               R1 eth2 -- [SW2] -- AAA .12 (FreeRADIUS), DB .54 (PostgreSQL)   (backend 10.65.1.0/24, Phase 5)
                               R1 eth3 -- eth0 [T1 transit AS64600] eth2 -- ROOT .test DNS 10.80.0.53     (Phase 9)
  [Cloud br-isp2-up] -- Fa0/0 [R2 IOS 2621XM AS64602] Fa1/0 -- eth1 T1;  R2 Fa0/1 -- [SW3] -- DNS2 .53, WWW2 .80 (Red Hat 6.2 on QEMU, 11.11) (10.67.0.0/24)

Usage: build-isp1.py [--dry-run] up | down      (run from the repo root; auth from local/secrets/gns3.env)
  up    creates the project, or reconciles an existing one: adds missing nodes and links, sets adapter counts, and
        rewrites only the config files that differ (each changed node is stopped, written, started). It never deletes
        a node or a volume, so the RADIUS/NOC database survives.
  down  deletes the project with all its volumes.
Images are pinned by digest (docs/versions.md). Node configs come from isp/gns3/isp1/, isp2/ and transit/.
shortcut: ISP2 and the transit share ISP1's project (one GNS3 project, no cross-project links); split it if the
  topology grows beyond one VM.
"""
import base64, json, os, subprocess, sys, time, urllib.error, urllib.request

API = "http://127.0.0.1:3080/v2"
NAME = "isp1"
FRR = "quay.io/frrouting/frr@sha256:e995beaa50fdc9edb35eadcfefa29b7f062cc06f2b812613789b68fa541554d2"
NGINX = "nginx@sha256:8eb04fe3b385090e9aa02961f77398ad09b6bf33ab07f6669a5bb7acce22c0d3"
DNS = "retro-dns:1"  # local build of isp/services/dns/Dockerfile (no registry digest)

def docker(image, adapters, volumes, files):
    return {"node_type": "docker", "properties": {"image": image, "adapters": adapters, "console_type": "none",
            "extra_volumes": volumes}, "files": files}

C = "isp/gns3/isp1/"
B = "isp/gns3/isp2/"
T = "isp/gns3/transit/"
U = "local/secrets/services-users"  # user:password lines (dialtest = PPP password); example: isp/gns3/isp1/services-users.example
H = C + "www/html/"
ARCHIVE = os.path.expanduser("~/RetroLab/build/archive-tree")  # Phase 11.10 (empty until harvested)
NODES = {
    "Cloud-NAS": {"node_type": "cloud", "properties": {"ports_mapping": [
        {"interface": "br-isp1-up", "name": "br-isp1-up", "port_number": 0, "type": "ethernet"}]}},
    "R1": docker("retro-r1:1", 4, ["/etc/frr"], {"etc/frr/frr.conf": C + "r1/frr.conf", "etc/frr/daemons": C + "r1/daemons",
                                                  "etc/frr/vtysh.conf": C + "r1/vtysh.conf",
                                                  "etc/frr/snmpd.conf": "local/secrets/r1-snmpd.conf"}),  # Phase 10
    # GNS3 2.2's ethernet_switch needs Dynamips; SW1 is a Linux bridge in a Docker node (FRR image has iproute2)
    "SW1": {"node_type": "docker", "properties": {"image": FRR, "adapters": 8, "console_type": "none",
            "start_command": "sh -c 'ip link add br0 type bridge; for i in 0 1 2 3 4 5 6 7; do ip link set eth$i master br0; "
                             "ip link set eth$i up; done; ip link set br0 up; exec sleep infinity'"}},
    "SW2": {"node_type": "docker", "properties": {"image": FRR, "adapters": 4, "console_type": "none",
            "start_command": "sh -c 'ip link add br0 type bridge; for i in 0 1 2 3; do ip link set eth$i master br0; "
                             "ip link set eth$i up; done; ip link set br0 up; exec sleep infinity'"}},
    "AAA": docker("retro-aaa:2", 1, ["/etc/retro"], {
        "etc/retro/radius.env": "local/secrets/radius.env", "etc/retro/users.sql": "local/secrets/radius-users.sql",
        "etc/retro/site-default": C + "aaa/site-default", "etc/retro/plans.sql": C + "aaa/plans.sql",
        "etc/network/interfaces": C + "aaa/interfaces"}),
    "DB": docker("retro-db:1", 1, ["/etc/retro", "/var/lib/postgresql"], {
        "etc/retro/radius.env": "local/secrets/radius.env", "etc/retro/pg_hba.conf": C + "db/pg_hba.conf",
        "etc/network/interfaces": C + "db/interfaces"}),
    "DNS": docker(DNS, 1, ["/etc/unbound"], {"etc/unbound/unbound.conf": C + "dns/unbound.conf",
                                             "etc/unbound/root.hints": C + "dns/root.hints",
                                             "etc/network/interfaces": C + "dns/interfaces"}),
    "WWW": docker("retro-www:1", 1, ["/etc/nginx/conf.d", "/usr/share/nginx/html", "/home", "/etc/retro"], {
        "etc/nginx/conf.d/default.conf": C + "www/default.conf", "usr/share/nginx/html/index.html": H + "index.html",
        "usr/share/nginx/html/search.html": H + "search.html", "usr/share/nginx/html/help.html": H + "help.html",
        "usr/share/nginx/html/led.gif": "isp/services/www-test/led.gif", "etc/retro/vsftpd.conf": C + "www/vsftpd.conf",
        "etc/retro/users": U, "home/dialtest/public_html/index.html": C + "www/dialtest-index.html",
        "etc/network/interfaces": C + "www/interfaces"}),
    "MAIL": docker("retro-mail:2", 1, ["/etc/retro", "/home", "/var/vmail"], {
        "etc/retro/main.cf": C + "mail/main.cf", "etc/retro/dovecot.conf": C + "mail/dovecot.conf",
        "etc/retro/radius.env": "local/secrets/radius.env",
        "etc/retro/users": U, "etc/network/interfaces": C + "mail/interfaces"}),
    "NEWS": docker("retro-news:1", 1, ["/etc/retro", "/var/spool/news"], {
        "etc/retro/readers.conf": C + "news/readers.conf", "etc/network/interfaces": C + "news/interfaces"}),
    "IRC": docker("retro-irc:1", 1, ["/etc/ngircd"], {
        "etc/ngircd/ngircd.conf": C + "irc/ngircd.conf", "etc/network/interfaces": C + "irc/interfaces"}),
    # Phase 11.10: the RetroNet Web Cache, plain nginx; site files from tools/archive.py tree (never in git)
    "CACHE": docker(NGINX, 1, ["/etc/nginx/conf.d", "/srv/archive"], {
        "etc/nginx/conf.d/default.conf": C + "cache/cache.conf", "etc/network/interfaces": C + "cache/interfaces",
        **{f"srv/archive/{os.path.relpath(os.path.join(r, f), ARCHIVE)}": os.path.join(r, f)
           for r, _, fs in os.walk(ARCHIVE) for f in fs}}),
    # Phase 11.3: Unix shell box (telnet); accounts from retro-provision
    "SHELL": docker("retro-shell:1", 1, ["/home", "/etc/retro"], {
        "etc/retro/motd": C + "shell/motd", "etc/retro/rules.sh": C + "shell/rules.sh",
        "etc/network/interfaces": C + "shell/interfaces"}),
    # Phase 9: transit AS64600 with the .test root, ISP2 BlueWave AS64602 (no MAIL/NEWS/IRC of its own yet)
    "T1": docker("retro-r1:1", 3, ["/etc/frr"], {"etc/frr/frr.conf": T + "t1/frr.conf", "etc/frr/daemons": T + "t1/daemons",
                                                  "etc/frr/vtysh.conf": T + "t1/vtysh.conf"}),
    "ROOT": docker(DNS, 1, ["/etc/unbound"], {"etc/unbound/unbound.conf": T + "root/unbound.conf",
                                              "etc/unbound/root.zone": T + "root/root.zone",
                                              "etc/network/interfaces": T + "root/interfaces"}),
    "Cloud-NAS2": {"node_type": "cloud", "properties": {"ports_mapping": [
        {"interface": "br-isp2-up", "name": "br-isp2-up", "port_number": 0, "type": "ethernet"}]}},
    # Phase 11.4 (D21): R2 is a Cisco 2621XM on dynamips (IOS 12.4(15)T14); Fa0/0 = adapter 0 port 0, Fa0/1 = 0/1,
    # NM-1FE-TX Fa1/0 = adapter 1. Console telnet on 5030 (GNS3 host 10.0.2.15, inside the VM; not forwarded).
    # The FRR R2 it replaced is kept stopped and unlinked as "R2-retired" (inverse: isp2/r2/frr.conf, git history).
    "R2": {"node_type": "dynamips", "console": 5030, "console_type": "telnet", "properties": {
        "platform": "c2600", "chassis": "2621XM", "image": "c2600-adventerprisek9-mz.124-15.T14.image", "ram": 256,
        "idlepc": "0x8028043c", "slot1": "NM-1FE-TX", "startup_config_content": open(B + "r2/ios-startup.cfg").read()}},
    "SW3": {"node_type": "docker", "properties": {"image": FRR, "adapters": 4, "console_type": "none",
            "start_command": "sh -c 'ip link add br0 type bridge; for i in 0 1 2 3; do ip link set eth$i master br0; "
                             "ip link set eth$i up; done; ip link set br0 up; exec sleep infinity'"}},
    "DNS2": docker(DNS, 1, ["/etc/unbound"], {"etc/unbound/unbound.conf": B + "dns/unbound.conf",
                                              "etc/unbound/root.hints": B + "dns/root.hints",
                                              "etc/network/interfaces": B + "dns/interfaces"}),
    # Phase 11.11 (D23): www.bluewave.test is a Red Hat 6.2 server (Apache 1.3.12) installed in 86Box, on QEMU TCG.
    # No console; its only NIC is the GNS3 link to SW3. The Docker WWW2 it replaced is kept as "WWW2-retired".
    "WWW2": {"node_type": "qemu", "console_type": "none", "properties": {
        "qemu_path": "/usr/bin/qemu-system-i386", "platform": "i386", "hda_disk_image": "rh62-www.qcow2", "hda_disk_interface": "ide", "ram": 64,
        "cpus": 1, "adapters": 1, "adapter_type": "rtl8139", "options": "-cpu pentium -display none", "linked_clone": True,
        "on_close": "power_off"}},
}
# (node, adapter, port) pairs
LINKS = [(("Cloud-NAS", 0, 0), ("R1", 0, 0)), (("R1", 1, 0), ("SW1", 0, 0)),
         (("SW1", 1, 0), ("DNS", 0, 0)), (("SW1", 2, 0), ("WWW", 0, 0)), (("SW1", 3, 0), ("MAIL", 0, 0)),
         (("SW1", 4, 0), ("NEWS", 0, 0)), (("SW1", 5, 0), ("IRC", 0, 0)), (("SW1", 6, 0), ("SHELL", 0, 0)), (("SW1", 7, 0), ("CACHE", 0, 0)),
         (("R1", 2, 0), ("SW2", 0, 0)), (("SW2", 1, 0), ("AAA", 0, 0)), (("SW2", 2, 0), ("DB", 0, 0)),
         (("R1", 3, 0), ("T1", 0, 0)), (("T1", 1, 0), ("R2", 1, 0)), (("T1", 2, 0), ("ROOT", 0, 0)),
         (("Cloud-NAS2", 0, 0), ("R2", 0, 0)), (("R2", 0, 1), ("SW3", 0, 0)),
         (("SW3", 1, 0), ("DNS2", 0, 0)), (("SW3", 2, 0), ("WWW2", 0, 0))]
# GNS3 link filters (ubridge): historic line speeds on the backbone (Phase 9, T9-07). delay = [ms, jitter ms]
FILTERS = {(("T1", 1, 0), ("R2", 1, 0)): {"delay": [40, 0]}}
POS = {"Cloud-NAS": (-300, 0), "R1": (-100, 0), "SW1": (100, 0), "DNS": (300, -160), "WWW": (300, -60),
       "MAIL": (300, 40), "NEWS": (300, 140), "IRC": (300, 240), "SHELL": (300, 340), "CACHE": (300, 440),
       "SW2": (-100, 200), "AAA": (-200, 340), "DB": (0, 340),
       "T1": (-100, -260), "ROOT": (100, -380), "R2": (-100, -520), "Cloud-NAS2": (-300, -520),
       "SW3": (100, -620), "DNS2": (300, -680), "WWW2": (300, -560)}

def auth():
    env = dict(l.strip().split("=", 1) for l in open("local/secrets/gns3.env") if "=" in l)
    return "Basic " + base64.b64encode(f'{env["GNS3_USER"]}:{env["GNS3_PASSWORD"]}'.encode()).decode()

def api(method, path, body=None, raw=None):
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    req = urllib.request.Request(API + path, data=data, method=method,
                                 headers={"Authorization": auth(), "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            b = r.read()
            return json.loads(b) if b else None
    except urllib.error.HTTPError as e:
        sys.exit(f"{method} {path}: HTTP {e.code}: {e.read().decode(errors='replace')[:500]}")

def node_file(pid, nid, path):
    """A node's file as bytes, or None if it doesn't exist yet."""
    req = urllib.request.Request(f"{API}/projects/{pid}/nodes/{nid}/files/{path}", headers={"Authorization": auth()})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        if e.code != 403:
            raise
    # 403: root-owned inside a running container; read it there instead (container GNS3.<name>.<project id>)
    name = next(nd["name"] for nd in api("GET", f"/projects/{pid}/nodes") if nd["node_id"] == nid)
    r = subprocess.run(["ssh", "-F", "local/ssh_config", "-o", "BatchMode=yes", "retrolab",
                        f"sudo docker exec GNS3.{name}.{pid} cat /{path}"], capture_output=True)
    return r.stdout if r.returncode == 0 else None

def find_project():
    return next((p for p in api("GET", "/projects") if p["name"] == NAME), None)

def up(dry):
    if dry:
        for n, spec in NODES.items():
            print("node", n, spec["node_type"], spec.get("properties", {}).get("image", "")[:40], sorted(spec.get("files", {})))
        for a, b in LINKS: print("link", a, "<->", b)
        p = find_project()
        print("project exists: up reconciles it" if p else "no project: up creates it")
        return
    p = find_project()
    if p:
        return reconcile(p["project_id"])
    pid = api("POST", "/projects", {"name": NAME, "auto_open": True, "auto_start": True})["project_id"]  # survives VM reboot
    ids = {}
    for n, spec in NODES.items():
        x, y = POS[n]
        body = {"name": n, "node_type": spec["node_type"], "compute_id": "local", "x": x, "y": y,
                "properties": spec.get("properties", {})} | {k: spec[k] for k in ("console", "console_type") if k in spec}
        ids[n] = api("POST", f"/projects/{pid}/nodes", body)["node_id"]
    for a, b in LINKS:
        api("POST", f"/projects/{pid}/links", {"nodes": [
            {"node_id": ids[a[0]], "adapter_number": a[1], "port_number": a[2]},
            {"node_id": ids[b[0]], "adapter_number": b[1], "port_number": b[2]}]})
    api("POST", f"/projects/{pid}/nodes/start", {})
    # GNS3 fills a Docker volume from the image on the node's first start (overwriting earlier writes), and the
    # files stay root-owned until the node stops. So: first start, stop, write configs, start again.
    api("POST", f"/projects/{pid}/nodes/stop", {})
    for n, spec in NODES.items():
        for dst, src in spec.get("files", {}).items():
            api("POST", f"/projects/{pid}/nodes/{ids[n]}/files/{dst}", raw=open(src, "rb").read())
    api("POST", f"/projects/{pid}/nodes/start", {})
    time.sleep(3)
    for nd in api("GET", f"/projects/{pid}/nodes"): print(nd["name"], nd["status"])
    print("project", pid)

def reconcile(pid):
    """Bring an existing project up to NODES/LINKS without deleting anything (Phase 9)."""
    api("POST", f"/projects/{pid}/open", {})
    have = {nd["name"]: nd for nd in api("GET", f"/projects/{pid}/nodes")}
    new, touch, resized = [], set(), False
    for n, spec in NODES.items():   # a node whose type changed (Phase 11.4: R2 FRR -> IOS) is retired, never deleted
        if n in have and have[n]["node_type"] != spec["node_type"]:
            nid = have.pop(n)["node_id"]
            api("POST", f"/projects/{pid}/nodes/{nid}/stop", {})
            for lk in api("GET", f"/projects/{pid}/nodes/{nid}/links"):
                api("DELETE", f"/projects/{pid}/links/{lk['link_id']}")
            api("PUT", f"/projects/{pid}/nodes/{nid}", {"name": f"{n}-retired"}); print(f"{n}: retired as {n}-retired")
    for n, spec in NODES.items():
        if n not in have:
            x, y = POS[n]
            have[n] = api("POST", f"/projects/{pid}/nodes", {"name": n, "node_type": spec["node_type"], "compute_id": "local",
                                                            "x": x, "y": y, "properties": spec.get("properties", {})}
                          | {k: spec[k] for k in ("console", "console_type") if k in spec})
            new.append(n); print("added node", n)
            continue
        want = spec.get("properties", {}).get("adapters")
        if want and have[n]["properties"].get("adapters") != want:   # docker adapters change only while stopped
            api("POST", f"/projects/{pid}/nodes/{have[n]['node_id']}/stop", {})
            have[n] = api("PUT", f"/projects/{pid}/nodes/{have[n]['node_id']}", {"properties": {"adapters": want}})
            touch.add(n); resized = True; print(f"{n}: adapters -> {want}")
    ids = {n: nd["node_id"] for n, nd in have.items()}
    used = {(l["node_id"], l["adapter_number"], l["port_number"])
            for lk in api("GET", f"/projects/{pid}/links") for l in lk["nodes"]}
    for a, b in LINKS:
        if (ids[a[0]], a[1], a[2]) in used or (ids[b[0]], b[1], b[2]) in used:
            continue
        api("POST", f"/projects/{pid}/links", {"nodes": [
            {"node_id": ids[a[0]], "adapter_number": a[1], "port_number": a[2]},
            {"node_id": ids[b[0]], "adapter_number": b[1], "port_number": b[2]}]})
        print("added link", a, b)
    for (a, b), f in FILTERS.items():
        lk = next(lk for lk in api("GET", f"/projects/{pid}/links")
                  if {(x["node_id"], x["adapter_number"], x["port_number"]) for x in lk["nodes"]}
                  == {(ids[a[0]], a[1], a[2]), (ids[b[0]], b[1], b[2])})
        if lk.get("filters") != f:
            api("PUT", f"/projects/{pid}/links/{lk['link_id']}", {"filters": f}); print("filter", a, b, f)
    for n in new:                       # first start fills the volumes; then write the configs (as in a fresh build)
        api("POST", f"/projects/{pid}/nodes/{ids[n]}/start", {})
    for n in new:
        api("POST", f"/projects/{pid}/nodes/{ids[n]}/stop", {})
    for n, spec in NODES.items():
        diff = [(d, s) for d, s in spec.get("files", {}).items()
                if n in new or node_file(pid, ids[n], d) != open(s, "rb").read()]
        if not diff:
            continue
        if n not in new:
            api("POST", f"/projects/{pid}/nodes/{ids[n]}/stop", {})
        for d, s in diff:
            api("POST", f"/projects/{pid}/nodes/{ids[n]}/files/{d}", raw=open(s, "rb").read())
        touch.add(n); print(f"{n}: wrote {[d for d, _ in diff]}")
    if resized:   # a docker node recreated with more adapters keeps its old links only on paper (Phase 9: R1's eth0-2
        api("POST", f"/projects/{pid}/close", {})     # carried nothing); reopening rebuilds every link from the project
        api("POST", f"/projects/{pid}/open", {})
    for nd in api("GET", f"/projects/{pid}/nodes"):   # every node, so one stopped by an interrupted run comes back
        if not nd["name"].endswith("-retired") and nd["status"] != "started":
            api("POST", f"/projects/{pid}/nodes/{nd['node_id']}/start", {})
    time.sleep(3)
    print({nd["name"]: nd["status"] for nd in api("GET", f"/projects/{pid}/nodes")})
    print("project", pid, "reconciled:", sorted(touch | set(new)) or "no change")

def down(dry):
    p = find_project()
    if not p: print("no project", NAME); return
    print("would delete" if dry else "deleting", p["project_id"])
    if dry: return
    api("POST", f"/projects/{p['project_id']}/open", {})
    api("POST", f"/projects/{p['project_id']}/nodes/stop", {})
    api("DELETE", f"/projects/{p['project_id']}")

if __name__ == "__main__":
    dry = "--dry-run" in sys.argv
    args = [a for a in sys.argv[1:] if a != "--dry-run"]
    if args not in (["up"], ["down"]): sys.exit(__doc__)
    (up if args[0] == "up" else down)(dry)

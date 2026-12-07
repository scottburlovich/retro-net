#!/usr/bin/env python3
"""Build (or delete) the ISP1 GNS3 project through the GNS3 2.2 API on 127.0.0.1:3080 (brief §2.1).

  [Cloud br-isp1-up] -- eth0 [R1 FRR] eth1 -- [SW1] -- DNS .53, WWW+FTP .80, MAIL .25, NEWS .119, IRC .66 (10.65.0.0/24)
                               R1 eth2 -- [SW2] -- AAA .12 (FreeRADIUS), DB .54 (PostgreSQL)   (backend 10.65.1.0/24, Phase 5)

Usage: build-isp1.py [--dry-run] up | down      (run from the repo root; auth from local/secrets/gns3.env)
Images are pinned by digest (docs/versions.md). Node configs come from isp/gns3/isp1/.
"""
import base64, json, sys, time, urllib.error, urllib.request

API = "http://127.0.0.1:3080/v2"
NAME = "isp1"
FRR = "quay.io/frrouting/frr@sha256:e995beaa50fdc9edb35eadcfefa29b7f062cc06f2b812613789b68fa541554d2"
NGINX = "nginx@sha256:8eb04fe3b385090e9aa02961f77398ad09b6bf33ab07f6669a5bb7acce22c0d3"
DNS = "retro-dns:1"  # local build of isp/services/dns/Dockerfile (no registry digest)

def docker(image, adapters, volumes, files):
    return {"node_type": "docker", "properties": {"image": image, "adapters": adapters, "console_type": "none",
            "extra_volumes": volumes}, "files": files}

C = "isp/gns3/isp1/"
U = "local/secrets/services-users"  # user:password lines (dialtest = PPP password); example: isp/gns3/isp1/services-users.example
H = C + "www/html/"
NODES = {
    "Cloud-NAS": {"node_type": "cloud", "properties": {"ports_mapping": [
        {"interface": "br-isp1-up", "name": "br-isp1-up", "port_number": 0, "type": "ethernet"}]}},
    "R1": docker("retro-r1:1", 3, ["/etc/frr"], {"etc/frr/frr.conf": C + "r1/frr.conf", "etc/frr/daemons": C + "r1/daemons",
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
}
# (node, adapter, port) pairs
LINKS = [(("Cloud-NAS", 0, 0), ("R1", 0, 0)), (("R1", 1, 0), ("SW1", 0, 0)),
         (("SW1", 1, 0), ("DNS", 0, 0)), (("SW1", 2, 0), ("WWW", 0, 0)), (("SW1", 3, 0), ("MAIL", 0, 0)),
         (("SW1", 4, 0), ("NEWS", 0, 0)), (("SW1", 5, 0), ("IRC", 0, 0)),
         (("R1", 2, 0), ("SW2", 0, 0)), (("SW2", 1, 0), ("AAA", 0, 0)), (("SW2", 2, 0), ("DB", 0, 0))]
POS = {"Cloud-NAS": (-300, 0), "R1": (-100, 0), "SW1": (100, 0), "DNS": (300, -160), "WWW": (300, -60),
       "MAIL": (300, 40), "NEWS": (300, 140), "IRC": (300, 240),
       "SW2": (-100, 200), "AAA": (-200, 340), "DB": (0, 340)}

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

def find_project():
    return next((p for p in api("GET", "/projects") if p["name"] == NAME), None)

def up(dry):
    if dry:
        for n, spec in NODES.items():
            print("node", n, spec["node_type"], spec.get("properties", {}).get("image", "")[:40], sorted(spec.get("files", {})))
        for a, b in LINKS: print("link", a, "<->", b)
        return
    if find_project(): sys.exit(f"project {NAME} already exists (run down first)")
    pid = api("POST", "/projects", {"name": NAME, "auto_open": True, "auto_start": True})["project_id"]  # survives VM reboot
    ids = {}
    for n, spec in NODES.items():
        x, y = POS[n]
        body = {"name": n, "node_type": spec["node_type"], "compute_id": "local", "x": x, "y": y,
                "properties": spec.get("properties", {})}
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

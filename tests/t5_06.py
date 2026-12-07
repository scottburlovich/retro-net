#!/usr/bin/env python3
"""T5-06: stop the AAA node through the GNS3 API (docker stop would lose its GNS3 links), check that a scripted call
is refused and its lease freed, start AAA again, check a call works. Run from the repo root on the host."""
import importlib.util, subprocess, sys, time

spec = importlib.util.spec_from_file_location("b", "isp/gns3/build-isp1.py"); b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)
pid = b.find_project()["project_id"]
aaa = next(n for n in b.api("GET", f"/projects/{pid}/nodes") if n["name"] == "AAA")["node_id"]
CALL = ('T4_LIB=1 . /tmp/t4_lines.sh; client_up 6 ""; a=$(wait_ip 6 %d); sleep 2; echo "addr=$a leases=$(leases_held) '
        'pppd=$(nas_pppd)"; client_down 6; sleep 3; echo "after: leases=$(leases_held) pppd=$(nas_pppd)"')

def nas(cmd):
    r = subprocess.run(["ssh", "-F", "local/ssh_config", "retrolab", "sudo bash -s"], input=cmd, text=True,
                       capture_output=True)
    return r.stdout.strip()

b.api("POST", f"/projects/{pid}/nodes/{aaa}/stop", {}); print("AAA stopped")
down = nas(CALL % 45); print("call with AAA down:", down)
b.api("POST", f"/projects/{pid}/nodes/{aaa}/start", {}); print("AAA started")
for _ in range(30):
    if "Ready to process" in nas("docker logs --tail 3 $(docker ps -q --filter name='^GNS3\\.AAA\\.') 2>&1"):
        break
    time.sleep(3)
up = nas(CALL % 90); print("call with AAA back:", up)
ok = ("addr= " in down and "after: leases=0 pppd=0" in down and "addr=10.64.1." in up and "after: leases=0" in up)
print("T5-06:", "PASS refused while AAA down, lease freed; works again after start" if ok else "FAIL")
sys.exit(0 if ok else 1)

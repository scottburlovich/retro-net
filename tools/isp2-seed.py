#!/usr/bin/env python3
"""Create ISP2 BlueWave's PPP accounts (Phase 9) if missing; synthetic values only, nothing printed.
  local/secrets/isp2.env              BW_PASS: password of the Win98 subscriber bwtest
  local/secrets/chap-secrets-nas      deployed as the NAS /etc/ppp/chap-secrets: bwtest, and t4b1..t4b3 (scripted
                                      test callers, password from local/secrets/t4.pass), all for server "bluewave"
ISP1 never reads this file: its pppd checks CHAP with the RADIUS plugin. Usage: isp2-seed.py [--dry-run]"""
import os, secrets, sys

S = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "local", "secrets")
ENV, CHAP = os.path.join(S, "isp2.env"), os.path.join(S, "chap-secrets-nas")

def write(path, text):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(text)

todo = [p for p in (ENV, CHAP) if not os.path.exists(p)]
print("create:", [os.path.basename(p) for p in todo] or "nothing")
if "--dry-run" not in sys.argv:
    if ENV in todo:
        write(ENV, f"BW_PASS={secrets.token_hex(5)}\n")
    if CHAP in todo:
        bw = dict(l.strip().split("=", 1) for l in open(ENV) if "=" in l)["BW_PASS"]
        t4 = open(os.path.join(S, "t4.pass")).read().strip()
        write(CHAP, "# /etc/ppp/chap-secrets (NAS). ISP1 RetroNet authenticates with RADIUS and never reads this file.\n"
                    "# ISP2 BlueWave (Phase 9, netns isp2): local accounts for server \"bluewave\".\n"
                    "# client\tserver\tsecret\tIP addresses\n"
                    f'bwtest\tbluewave\t"{bw}"\t*\n' +
                    "".join(f't4b{i}\tbluewave\t"{t4}"\t*\n' for i in (1, 2, 3)))

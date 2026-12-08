#!/usr/bin/env python3
"""Create local/secrets/sbbs.env for Synchronet (Phase 7, D15) if missing: SBBS_SYSPASS (system password),
SBBS_SYSOP_PASS (user 1, NightOwl). Synthetic values only; nothing is printed. Usage: bbs-seed.py [--dry-run]"""
import os, secrets, sys

P = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "local", "secrets", "sbbs.env")
print("create:", "nothing" if os.path.exists(P) else "sbbs.env")
if "--dry-run" not in sys.argv and not os.path.exists(P):
    fd = os.open(P, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as f:  # Synchronet passwords are upper-cased and at most 40 chars
        f.write(f"SBBS_SYSPASS={secrets.token_hex(6).upper()}\nSBBS_SYSOP_PASS={secrets.token_hex(6).upper()}\n")

#!/usr/bin/python3 -I
"""Read-only view of Synchronet node 1's screen for the Win98 BBS test (run as root on the NAS):
streams what node 1 sends its caller from ctrl/localspy1.sock to stdout, ANSI codes removed. Never writes to the socket
(the spy socket also accepts keystrokes). Usage: sbbs_spy.py [SECS]   (default 900; exits at the deadline)"""
import re, socket, sys, time

s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM); s.connect("/sbbs/ctrl/localspy1.sock"); s.settimeout(1)
end = time.time() + float(sys.argv[1] if len(sys.argv) > 1 else 900)
while time.time() < end:
    try:
        d = s.recv(4096)
    except socket.timeout:
        continue
    if not d:
        time.sleep(1); continue
    sys.stdout.write(re.sub(rb"\x1b\[[0-9;?=]*[A-Za-z]", b"", d).decode("cp437", "replace")); sys.stdout.flush()

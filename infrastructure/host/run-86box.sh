#!/bin/bash
# Fail-closed launcher: 86Box only ever runs inside the network sandbox profile.
# Usage: run-86box.sh [--dry-run] [--self-test] [--automation] [--hold] [--copied] <machine-dir>
#   --automation: 86Box control socket at $RUNDIR/<machine>.sock (Unix socket only; needs an AUTOMATION=ON build). --hold: start paused. --copied: machine dir is a fresh clone (skips 86Box's moved/copied dialog).
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
PROFILE="$HERE/86box-sandbox.sb"
LAB="${RETROLAB:-$HOME/RetroLab}"
APP="${RETRO_86BOX:-$LAB/apps/86Box-6.0/86Box.app/Contents/MacOS/86Box}"
ROMS="${RETRO_ROMS:-$LAB/roms/v6.0}"
SBX=/usr/bin/sandbox-exec
RUNDIR="$LAB/run"; mkdir -p "$RUNDIR"
die() { echo "run-86box: REFUSING TO START: $*" >&2; exit 1; }

dry=0; only_test=0; auto=0; hold=0; copied=0
while [[ $# -gt 0 && $1 == --* ]]; do
  case $1 in --dry-run) dry=1;; --self-test) only_test=1;; --automation) auto=1;; --hold) hold=1;; --copied) copied=1;; *) die "unknown option $1";; esac; shift
done

[[ -x $SBX ]] || die "sandbox-exec missing"
[[ -r $PROFILE ]] || die "profile missing: $PROFILE"

# Self-test: under the profile, blocked targets must fail with EPERM; the transport must not.
probe() { "$SBX" -D RUNDIR="$RUNDIR" -f "$PROFILE" /usr/bin/python3 -I -c '
import socket,sys,errno
s=socket.socket(socket.AF_INET,socket.SOCK_STREAM); s.settimeout(2)
try: s.connect((sys.argv[1],int(sys.argv[2]))); print("connected")
except OSError as e: print("eperm" if e.errno==errno.EPERM else "other")' "$1" "$2" 2>/dev/null || echo "error"; }
for t in "127.0.0.1 5402" "127.0.0.1 5404" "127.0.0.1 5500" "127.0.0.1 22" "1.1.1.1 80" "192.168.1.1 80"; do
  r=$(probe $t); [[ $r == eperm ]] || die "self-test: $t not blocked (got $r)"
done
for p in 5401 5403 5411 5471 5499; do  # Phase 7 number plan (docs/phase-7-approval.md); "other" is fine if nothing listens yet
  r=$(probe 127.0.0.1 $p); [[ $r != eperm && $r != error ]] || die "self-test: transport 127.0.0.1:$p blocked (got $r)"
done
"$SBX" -D RUNDIR="$RUNDIR" -f "$PROFILE" /bin/sh -c 'exec 3<>/dev/tcp/127.0.0.1/5402' 2>/dev/null && die "self-test: shell connect not blocked" || true
r=$("$SBX" -D RUNDIR="$RUNDIR" -f "$PROFILE" /usr/bin/python3 -I -c 'import socket
try: socket.gethostbyname("example.com"); print("resolved")
except OSError: print("blocked")' 2>/dev/null || echo error)
[[ $r == blocked ]] || die "self-test: DNS resolution not blocked (got $r)"
# Unix sockets may be bound only under RUNDIR; TCP listening is never allowed.
ubind() { "$SBX" -D RUNDIR="$RUNDIR" -f "$PROFILE" /usr/bin/python3 -I -c '
import socket,sys,os
fam=socket.AF_UNIX if sys.argv[1]=="unix" else socket.AF_INET
s=socket.socket(fam)
try:
    s.bind(sys.argv[2] if fam==socket.AF_UNIX else ("127.0.0.1",0)); s.listen(1); print("bound")
except OSError: print("denied")
finally:
    if fam==socket.AF_UNIX and os.path.exists(sys.argv[2]): os.unlink(sys.argv[2])' "$1" "$2" 2>/dev/null || echo error; }
[[ $(ubind unix "$RUNDIR/.selftest.sock") == bound ]] || die "self-test: automation socket dir not bindable"
[[ $(ubind unix "$LAB/.selftest.sock") == denied ]] || die "self-test: unix bind outside $RUNDIR not blocked"
[[ $(ubind tcp x) == denied ]] || die "self-test: TCP listen not blocked"
echo "run-86box: self-test passed (only localhost:5401/5403/5411/5471/5499 reachable, no DNS, no listeners except unix sockets in $RUNDIR)"
[[ $only_test == 1 ]] && exit 0

[[ $# -eq 1 ]] || die "usage: $0 [--dry-run] [--self-test] <machine-dir>"
VM="$(cd "$1" && pwd)"
[[ -x $APP ]] || die "86Box not found: $APP"
[[ -d $ROMS ]] || die "ROM path not found: $ROMS"
CFG="$VM/86box.cfg"; [[ -r $CFG ]] || die "no 86box.cfg in $VM"
# In v6.0 the modem is a "network card" (net_0N_card = modem); every other card is a real NIC.
grep -E '^\s*net_0[1-4]_card\s*=' "$CFG" | grep -qvE '=\s*(modem|none)\s*$' && die "machine has a NIC configured (only the modem is allowed)"
grep -E '^\s*net_0[1-4]_net_type\s*=' "$CFG" | grep -qvE '=\s*none\s*$' && die "a network backend is configured (net_type must be none)"
grep -qE '^\s*listen_port\s*=\s*[1-9]' "$CFG" && die "modem dial-in listener enabled"
# 7.0 dev builds can also attach the modem as a serial/char backend: only the network-card modem is allowed
grep -E '=\s*modem\s*$' "$CFG" | grep -qvE '^\s*net_0[1-4]_card\s*=' && die "modem attached other than as net_0N_card"
cmd=("$SBX" -D RUNDIR="$RUNDIR" -f "$PROFILE" "$APP" -R "$ROMS" -P "$VM")
[[ $copied == 1 ]] && cmd+=(--assume_copied_vm)
if [[ $auto == 1 ]]; then
  "$SBX" -D RUNDIR="$RUNDIR" -f "$PROFILE" "$APP" --help 2>&1 | grep -q -- '--automation endpoint' || die "--automation needs an AUTOMATION=ON build ($APP)"
  SOCK="$RUNDIR/$(basename "$VM").sock"; rm -f "$SOCK"
  cmd+=(--automation "unix:$SOCK"); [[ $hold == 1 ]] && cmd+=(--automation-hold)
fi
if [[ $dry == 1 ]]; then printf '%q ' "${cmd[@]}"; echo; exit 0; fi
exec "${cmd[@]}"

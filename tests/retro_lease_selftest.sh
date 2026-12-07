#!/bin/sh
# Self-test for isp/ppp/retro-lease without pppd (runs anywhere with util-linux flock, e.g. the NAS):
# four holders get .10-.13, a fifth is refused, killing a holder (-9) frees its address for the next caller.
set -eu
W=$(cd "$(dirname "$0")/.." && pwd)/isp/ppp/retro-lease
T=$(mktemp -d); trap 'kill $(cat "$T"/pids 2>/dev/null) 2>/dev/null; rm -rf "$T"' EXIT
FAKE="$T/fake-pppd"; printf '#!/bin/sh\necho "$3" >> %s/got\nexec sleep 300\n' "$T" > "$FAKE"; chmod +x "$FAKE"
run() { RETRO_LEASE_DIR="$T/lease" RETRO_PPPD="$FAKE" sh "$W" & echo $! >> "$T/pids"; sleep 0.3; }
for i in 1 2 3 4; do run; done
[ "$(sort "$T/got" | tr '\n' ' ')" = "10.64.0.1:10.64.1.10 10.64.0.1:10.64.1.11 10.64.0.1:10.64.1.12 10.64.0.1:10.64.1.13 " ] || { echo FAIL unique; cat "$T/got"; exit 1; }
RETRO_LEASE_DIR="$T/lease" RETRO_PPPD="$FAKE" sh "$W" && { echo "FAIL 5th got a line"; exit 1; }
kill -9 "$(sed -n 2p "$T/pids")"; sleep 0.3; : > "$T/got"; run
[ "$(cat "$T/got")" = "10.64.0.1:10.64.1.11" ] || { echo "FAIL freed address not reused: $(cat "$T/got")"; exit 1; }
echo "retro-lease self-test: PASS (unique, 5th refused, kill -9 frees)"

#!/bin/sh
# Phase 7 tests from inside the NAS VM with scripted callers (no Win98): T7-05 noisy line, T7-06 call records,
# T7-07 failure cleanup, plus the scripted BBS call (T7-04's server side). Uses the t4 client helpers (t4_lines.sh).
# Run on the NAS:  sudo sh t7_lines.sh all     (copy t4_lines.sh and t7_bbs_client.py to /tmp first; labctl test t7 does)
set -u
T4_LIB=1; . /tmp/t4_lines.sh
CDR=/var/log/retro-isp/cdr.log
now() { date +%s.%N; }
cdr_last() { tail -n "${2:-1}" "$CDR" | grep "\"number\": \"$1\"" | tail -1; }
secs_ok() { python3 -I -c 'import json,sys; r=json.loads(sys.argv[1]); d=abs(r["secs"]-float(sys.argv[2])); print("ok" if d<=2 else "off", round(d,1))' "$1" "$2"; }
fetch() { # $1 client index: 5 x 64 KiB from the NAS web server through the PPP link, prints seconds and sha256 match
    t=$(now); ok=1
    for _ in 1 2 3 4 5; do
        h=$(ip netns exec "t4c$1" busybox wget -q -T 60 -O - http://10.64.0.1/allbytes.dat | sha256sum | cut -c1-16)
        [ "$h" = "$(sha256sum /srv/www-test/allbytes.dat | cut -c1-16)" ] || ok=0
    done
    echo "$(python3 -c "print(round($(now)-$t,2))") $ok"
}
nas_if() { ip -o addr | awk -v p="peer $1/" 'index($0,p){print $2}'; }
rx_err() { ip -s link show "$1" | awk '/RX:/{getline; print $3}'; }

t705() {
    T4_PORT=5401 client_up 1 ""; a=$(wait_ip 1 90); clean=$(fetch 1); client_down 1
    j0=$(date '+%F %T'); T4_PORT=5403 client_up 1 ""; b=$(wait_ip 1 120)
    noisy=$(fetch 1); i=$(nas_if "$b"); e_nas=$(rx_err "$i"); e_cli=$(ip netns exec t4c1 sh -c 'ip -s link show ppp0' | awk '/RX:/{getline; print $3}')
    client_down 1; sleep 2
    flips=$(journalctl -t retro-noise --since "$j0" --no-pager -o cat | tail -1)
    selft=$(/usr/local/sbin/retro-noise --self-test)
    set -- $clean; tc=$1 okc=$2; set -- $noisy; tn=$1 okn=$2
    echo "T7-05 detail: clean ${tc}s sha_ok=$okc ($a); noisy ${tn}s sha_ok=$okn ($b); rx errors NAS $i=$e_nas client=$e_cli; $flips; $selft"
    [ -n "$b" ] && [ "$okn" = 1 ] && python3 -c "import sys; sys.exit(0 if $tn > $tc else 1)" && [ "${e_nas:-0}" -gt 0 -o "${e_cli:-0}" -gt 0 ] \
        && res T7-05 "PASS PPP up on 5550143, pages intact but slower (${tc}s -> ${tn}s), FCS errors NAS=$e_nas client=$e_cli" \
        || res T7-05 "FAIL ip=$b sha_ok=$okn clean=${tc}s noisy=${tn}s errors=$e_nas/$e_cli"
}

t706() {
    out=""; fail=0
    # connected: a 20 s PPP call on 5550142
    t=$(now); client_up 1 ""; wait_ip 1 90 > /dev/null; sleep 20
    kill "$(cat "$R/socat1")"; d=$(python3 -c "print($(now)-$t)"); sleep 4; client_down 1
    r=$(cdr_last 5550142 3); s=$(secs_ok "$r" "$d"); echo "T7-06 connected: $r (client ${d%.*}s, $s)"
    echo "$r" | grep -q '"outcome": "connected"' && echo "$r" | grep -q '"user": "t4c1"' && [ "${s% *}" = ok ] || fail=1
    # auth fail: wrong password
    t=$(now); client_up 6 "password wrong-on-purpose"; for _ in $(seq 1 30); do kill -0 "$(cat "$R/pppd6")" 2>/dev/null || break; sleep 1; done
    d=$(python3 -c "print($(now)-$t)"); client_down 6; sleep 2
    r=$(cdr_last 5550142 3); s=$(secs_ok "$r" "$d"); echo "T7-06 auth fail: $r (client ${d%.*}s, $s)"
    echo "$r" | grep -q '"outcome": "auth_fail"' && [ "${s% *}" = ok ] || fail=1
    # busy number
    t=$(now); timeout 10 socat -u TCP:10.0.2.15:5499 - > /dev/null 2>&1; d=$(python3 -c "print($(now)-$t)"); sleep 1
    r=$(cdr_last 5550199); s=$(secs_ok "$r" "$d"); echo "T7-06 busy number: $r (client ${d%.*}s, $s)"
    echo "$r" | grep -q '"outcome": "busy"' && [ "${s% *}" = ok ] || fail=1
    # full hunt group: 4 lines up, the 5th call is busy (and closes before any byte)
    for i in 1 2 3 4; do client_up $i ""; done; for i in 1 2 3 4; do wait_ip $i 90 > /dev/null; done
    t=$(now); n=$(timeout 10 socat -u TCP:10.0.2.15:5401 - 2>/dev/null | wc -c); d=$(python3 -c "print($(now)-$t)"); sleep 1
    r=$(cdr_last 5550142); s=$(secs_ok "$r" "$d"); echo "T7-06 5th call: $r ($n bytes before hang-up, client ${d%.*}s, $s)"
    echo "$r" | grep -q '"outcome": "busy"' && [ "$n" = 0 ] && [ "${s% *}" = ok ] || fail=1
    for i in 1 2 3 4; do client_down $i; done
    [ $fail = 0 ] && res T7-06 "PASS connected/auth_fail/busy/full-group records, durations within 2 s" || res T7-06 "FAIL (see detail lines)"
}

bbs_call() {
    r=$(python3 -I /tmp/t7_bbs_client.py); echo "T7-04 scripted: $r"
    want=$(sha256sum /srv/retro-bbs/files/FOXTEST.TXT | cut -d' ' -f1)
    c=$(cdr_last 5550171); echo "T7-04 scripted CDR: $c"
    echo "$r" | python3 -I -c 'import json,sys; r=json.loads(sys.stdin.read()); w=sys.argv[1]
ok=all(r.get(k) for k in ("main_menu","read_welcome","posted","listed_24480","goodbye","hung_up")) and r["rz_rc"]==0 and r["zmodem_sha256"]==w
sys.exit(0 if ok else 1)' "$want" && echo "$c" | grep -qi "\"outcome\": \"connected\".*\"user\": \"$(echo "$r" | sed 's/.*"alias": "\([^"]*\)".*/\1/')\"" \
        && res T7-04s "PASS Synchronet sign-up, welcome mail, post, ZMODEM download (sha256 match), logoff; CDR connected with the alias" || res T7-04s "FAIL"
}

t707() {
    # BBS line killed mid-call, while it is connected to Synchronet (the client presses Enter at once)
    python3 -I /tmp/t7_bbs_client.py --hold 25 > /tmp/t7hold.json & cp=$!; sleep 10
    # only the line itself: retro-cdr's and socat's command lines name it too
    pkill -9 -f '^/usr/bin/python3 -I /usr/local/bin/retro-sbbs-line'; sleep 10
    gone=$(kill -0 $cp 2>/dev/null && echo no || echo yes); wait $cp 2>/dev/null
    orphans=$(pgrep -fc '^/usr/bin/python3 -I /usr/local/bin/retro-sbbs-line|^sz ' || true); c=$(cdr_last 5550171)
    node=$(od -An -tu1 -N1 /sbbs/ctrl/node.dab | tr -d ' ')   # node_t status: 0 = waiting for a call
    [ "$node" = 0 ] || orphans="$orphans+node1:$node"
    echo "T7-07 bbs: client hung up=$gone orphans=$orphans node1=$node cdr=$c"
    # noise relay killed mid-call
    T4_PORT=5403 client_up 1 ""; b=$(wait_ip 1 120); pkill -9 -f '^/usr/bin/python3 -I /usr/local/sbin/retro-noise'; sleep 6
    held=$(leases_held); p=$(nas_pppd); ifs=$(ip -o link show | grep -c ' ppp' || true); client_down 1
    c2=$(cdr_last 5550143); echo "T7-07 noise: was $b; leases=$held pppd=$p ifaces=$ifs cdr=$c2"
    [ "$gone" = yes ] && [ "$orphans" = 0 ] && [ -n "$b" ] && [ "$held" = 0 ] && [ "$p" = 0 ] && [ "$ifs" = 0 ] \
        && res T7-07 "PASS BBS kill: call ended, no orphans; noise kill: lease, pppd and ppp iface freed" || res T7-07 "FAIL"
}

case "${1:-}" in
    all) bbs_call; t705; t706; t707; cleanup ;;
    t704s) bbs_call ;; t705) t705 ;; t706) t706 ;; t707) t707 ;;
    *) echo "usage: $0 all | t704s | t705 | t706 | t707"; exit 2 ;;
esac

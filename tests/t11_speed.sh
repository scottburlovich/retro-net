#!/bin/sh
# Phase 11.1 tests from inside the NAS VM: per-plan V.90/V.34 shaping (retro-shape), the roadmap's T3-04..06.
# Scripted client t4c3 is moved to plan unlimited (v90), then hobbyist (v34), and back to lab at the end.
# Run on the NAS:  sudo sh t11_speed.sh [all|speed|leak]   (labctl test t11 copies t4_lines.sh and this file)
set -u
T4_LIB=1; . /tmp/t4_lines.sh
F=/srv/www-test/allbytes.dat; BYTES=$(stat -c %s $F)
secs() { python3 -c "import time; print(time.time())"; }
kbit() { python3 -c "print(round($BYTES*8/($2-$1)/1000, 1))"; }
retrans() { ${1:-} nstat -az TcpRetransSegs TcpOutSegs | awk '/TcpRetransSegs/{r=$2} /TcpOutSegs/{o=$2} END{print r, o}'; }
near() { python3 -c "import sys; sys.exit(0 if abs($1-$2)/$2 <= 0.10 else 1)"; }  # within 10 %
on_plan() { ispctl plan t4c3 "$1" > /dev/null; }
restore() { client_down 3; on_plan lab; }

measure() { # $1 plan $2 expected down $3 expected up (bit/s, IP); prints and returns ok/fail
    on_plan "$1"; client_up 3 "" > /dev/null; ip=$(wait_ip 3 90) || { echo "T11-1 $1: no IP"; return 1; }
    i=$(ip -o addr | awk -v p="peer $ip/" 'index($0,p){print $2}'); sleep 2
    attr=$(awk '$1=="Filter-Id"{print $2}' "/var/run/radattr.$i" 2>/dev/null)
    k=$(cat /run/retro-isp/session/$ip | cut -d' ' -f1); ifb=$(ip -o link | grep -o "ifb-l[0-9]*" | head -1)
    # down: the client fetches from the NAS web server; up: the NAS fetches from a web server in the client's netns
    r0=$(retrans); t0=$(secs); ip netns exec t4c3 busybox wget -q -T 120 -O /dev/null http://10.64.0.1/allbytes.dat; t1=$(secs); r1=$(retrans)
    ip netns exec t4c3 busybox httpd -p "$ip:8080" -h /srv/www-test; sleep 1
    c0=$(retrans "ip netns exec t4c3"); t2=$(secs); busybox wget -q -T 120 -O /dev/null "http://$ip:8080/allbytes.dat"; t3=$(secs); c1=$(retrans "ip netns exec t4c3")
    pkill -f "busybox httpd -p $ip:8080"
    down=$(kbit "$t0" "$t1"); up=$(kbit "$t2" "$t3")
    # goodput target: rate x TCP payload / IP packet (1448/1500 with timestamps)
    ed=$(python3 -c "print(round($2*1448/1500/1000, 1))"); eu=$(python3 -c "print(round($3*1448/1500/1000, 1))")
    set -- $r0; set -- $r1 $1 $2; dr=$(( $1 - $3 )); do_=$(( $2 - $4 ))
    set -- $c0; set -- $c1 $1 $2; ur=$(( $1 - $3 )); uo=$(( $2 - $4 ))
    echo "T11-1 detail $PLAN_NAME: $ip on $i, Filter-Id=$attr, ifb=$ifb; down $down kbit/s (want $ed), up $up kbit/s (want $eu); retransmits down $dr/$do_ segs, up $ur/$uo"
    client_down 3
    near "$down" "$ed" && near "$up" "$eu" && [ $((dr * 20)) -le "$do_" ] && [ $((ur * 20)) -le "$uo" ]
}

speed() {
    PLAN_NAME=unlimited; measure unlimited 48000 31200 && a=ok || a=fail
    PLAN_NAME=hobbyist; measure hobbyist 33600 33600 && b=ok || b=fail
    on_plan lab; client_up 3 "" > /dev/null; ip=$(wait_ip 3 90); t0=$(secs)
    ip netns exec t4c3 busybox wget -q -T 60 -O /dev/null http://10.64.0.1/allbytes.dat; t1=$(secs); client_down 3
    lab=$(kbit "$t0" "$t1"); echo "T11-1 detail lab (unshaped): down $lab kbit/s"
    [ $a = ok ] && res T11-1a "PASS unlimited = v90 (48k/31.2k), within 10 %" || res T11-1a "FAIL unlimited (see detail)"
    [ $b = ok ] && res T11-1b "PASS hobbyist = v34 (33.6k both ways), within 10 %" || res T11-1b "FAIL hobbyist (see detail)"
    python3 -c "import sys; sys.exit(0 if $lab > 60 else 1)" && res T11-1c "PASS plan lab unshaped ($lab kbit/s)" || res T11-1c "FAIL lab $lab kbit/s"
    echo "T11-1 retransmits: under 5 % of segments each way (in the a/b checks)"
}

leak() {
    on_plan unlimited; fail=0
    for c in $(seq 1 20); do client_up 3 "" > /dev/null; wait_ip 3 90 > /dev/null || fail=$((fail+1)); client_down 3; done
    sleep 2; a=$(ip -o link | grep -c "ifb-l")
    client_up 3 "" > /dev/null; ip=$(wait_ip 3 90); sleep 2; during=$(ip -o link | grep -c "ifb-l")
    pid=$(cut -d' ' -f2 /run/retro-isp/session/$ip); kill -9 "$pid"; sleep 4; client_down 3; sleep 2
    b=$(ip -o link | grep -c "ifb-l")
    # the same user (unlimited: Simultaneous-Use 1) must get back in: retro-cdr closed the killed call's accounting
    client_up 3 "" > /dev/null; again=$(wait_ip 3 60 || echo none); client_down 3; sleep 2
    stale=$(ls /run/retro-isp/session | wc -l)
    client_up 3 "password wrong-on-purpose" > /dev/null; sleep 15; client_down 3; sleep 2
    c=$(ip -o link | grep -c "ifb-l"); q=$(tc qdisc show | grep -c "dev ppp")
    echo "T11-1d detail: 20 calls (fail $fail): ifb after $a; during a call $during; after NAS pppd kill -9 $b; redial after kill -9: $again; session files left $stale; after auth failure $c; ppp qdiscs left $q"
    on_plan lab
    [ $fail = 0 ] && [ "$a" = 0 ] && [ "$during" = 1 ] && [ "$b" = 0 ] && [ "$again" != none ] && [ "$stale" = 0 ] && [ "$c" = 0 ] && [ "$q" = 0 ] \
        && res T11-1d "PASS no leaked ifb after 20 calls, kill -9 and an auth failure; the killed user redials at once" || res T11-1d "FAIL (see detail)"
}

trap restore EXIT
case "${1:-all}" in
    all) cleanup; pkill -f "/run/t[4]/"; sleep 3; speed; leak ;;
    *) "$1" ;;
esac

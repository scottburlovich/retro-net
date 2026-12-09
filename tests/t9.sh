#!/bin/sh
# Phase 9 tests from inside the NAS VM (no Win98): two ISPs and a transit over eBGP. Scripted subscribers:
# ISP1 = t4c2 on 5401 (RADIUS), ISP2 = t4b1 (netns t4c1) on 5411 (local CHAP, server bluewave).
# Run on the NAS:  sudo sh t9.sh [all|t901|...|t9n]   (labctl test t9 copies t4_lines.sh and this file to /tmp)
set -u
T4_LIB=1; . /tmp/t4_lines.sh
PROJ=fa6a841f-927a-4c8e-8d06-80586a43b48c
vty() { n=$1; shift; for c in "$@"; do set -- "$@" -c "$c"; shift; done; docker exec "GNS3.$n.$PROJ" vtysh "$@"; }
# Phase 11.4: R2 is IOS on dynamips, driven over its console (ios_con.py, copied to /tmp by labctl)
ios() { printf '%s\n' "$@" | python3 -I /tmp/ios_con.py; }
routes() {
    if [ "$1" = R2 ]; then ios "show ip bgp" | python3 -I -c 'import re,sys; print(" ".join(sorted(set(re.findall(r"^[*srdhiS>]{1,3}\s*(\d+\.\d+\.\d+\.\d+(?:/\d+)?)", sys.stdin.read(), re.M)))))'
    else vty "$1" "show ip bgp json" | python3 -I -c 'import json,sys; print(" ".join(sorted(json.load(sys.stdin)["routes"])))'; fi
}
AGG="10.64.0.0/15 10.66.0.0/15 10.80.0.0/16"
# not in $(...): the background socat would hold the substitution's pipe open. Sets A1 / A2.
isp1_up() { client_up 2 "" > /dev/null; A1=$(wait_ip 2 90) && ip -n t4c2 route replace default dev ppp0; }
isp2_up() { T4_PORT=5411 T4_USER=t4b T4_REMOTE=bluewave client_up 1 "" > /dev/null; A2=$(wait_ip 1 90) && ip -n t4c1 route replace default dev ppp0; }
look() { ip netns exec "t4c$1" busybox nslookup "$2" "$3" 2>/dev/null | awk '/^Address/{a=$NF} END{print a}'; }  # last answer
title() { ip netns exec "t4c$1" busybox wget -q -T "${4:-10}" -O - --header "Host: $3" "http://$2/" 2>/dev/null | sed -n 's:.*<TITLE>\(.*\)</TITLE>.*:\1:p'; }

t901() {
    s=""; for n in R1 T1; do s="$s $n:$(vty $n "show bgp summary json" | python3 -I -c 'import json,sys; print(",".join(p["state"] for p in json.load(sys.stdin)["ipv4Unicast"]["peers"].values()))')"; done
    s="$s R2:$(ios "show ip bgp summary" | awk '$1=="10.80.255.5"{print ($NF ~ /^[0-9]+$/) ? "Established" : $NF}')"
    r1=$(routes R1); t1=$(routes T1); r2=$(routes R2); echo "T9-01 detail: sessions$s; R1 [$r1] T1 [$t1] R2 [$r2]"
    bad=$(echo "$s" | tr ' ,' '\n\n' | grep -v '^$' | sed 's/^.*://' | grep -vc Established)
    [ "$bad" = 0 ] && [ "$r1" = "$AGG" ] && [ "$t1" = "$AGG" ] && [ "$r2" = "$AGG" ] \
        && res T9-01 "PASS R1-T1 and T1-R2 Established; every table holds exactly $AGG" || res T9-01 "FAIL (see detail)"
}

t902() {
    A1=""; A2=""; isp1_up; isp2_up; a=$A1; b=$A2
    x1=$(look 2 www.bluewave.test 10.65.0.53); x2=$(look 1 www.retronet.test 10.67.0.53)
    h1=$(title 2 "$x1" www.bluewave.test); h2=$(title 1 "$x2" www.retronet.test)
    echo "T9-02 detail: ISP1 $a resolves www.bluewave.test=$x1 -> '$h1'; ISP2 $b resolves www.retronet.test=$x2 -> '$h2'"
    [ "$x1" = 10.67.0.80 ] && [ "$x2" = 10.65.0.80 ] && [ "$h1" = "BlueWave Internet" ] && [ "$h2" = "RetroNet Home" ] \
        && res T9-02 "PASS both subscribers resolve and load the other ISP's home page over BGP" || res T9-02 "FAIL (see detail)"
}

t903() {  # needs t902's clients up
    t0=$(date +%s); ios "conf t" "router bgp 64602" "address-family ipv4" "no network 10.66.0.0 mask 255.254.0.0" "end" > /dev/null
    down=""; for _ in $(seq 1 45); do [ -z "$(title 2 10.67.0.80 www.bluewave.test 2)" ] && { down=$(( $(date +%s) - t0 )); break; }; sleep 1; done
    r1=$(routes R1); t1=$(date +%s)
    ios "conf t" "router bgp 64602" "address-family ipv4" "network 10.66.0.0 mask 255.254.0.0" "end" > /dev/null
    up=""; for _ in $(seq 1 45); do [ -n "$(title 2 10.67.0.80 www.bluewave.test 2)" ] && { up=$(( $(date +%s) - t1 )); break; }; sleep 1; done
    echo "T9-03 detail: withdraw -> ISP1 lost BlueWave after ${down:-never}s (R1 table [$r1]); re-announce -> back after ${up:-never}s; R1 now [$(routes R1)]"
    [ -n "$down" ] && [ "$down" -le 30 ] && [ -n "$up" ] && ! echo "$r1" | grep -q 10.66.0.0 \
        && res T9-03 "PASS withdraw breaks ISP1->ISP2 in ${down}s (hold 30 s), re-announce restores in ${up}s" || res T9-03 "FAIL (see detail)"
}

t904() {  # needs both clients up
    r=$(ip -n isp2 route | grep -v "dev isp2-up proto kernel" | grep -v "dev ppp" | grep -vc "via 10.66.255.2 dev isp2-up")
    l2=$(ip -n isp2 -o link | cut -d: -f2 | tr -d ' ' | sed 's/@.*//' | tr '\n' ' ')
    l1=$(ip -o link | cut -d: -f2 | tr -d ' ' | sed 's/@.*//' | tr '\n' ' ')
    p1=$(ip -o addr | grep -c "peer 10.66."); p2=$(ip -n isp2 -o addr | grep -c "peer 10.64.")
    echo "T9-04 detail: isp2 links [$l2]; root links [$l1]; isp2 routes not via the uplink: $r; ISP2 peers in root: $p1; ISP1 peers in isp2: $p2"
    [ "$r" = 0 ] && [ "$p1" = 0 ] && [ "$p2" = 0 ] && ! echo " $l1" | grep -q " isp2-up " && ! echo " $l2" | grep -q "br-isp1-up" \
        && ip -n isp2 -o link | grep -q ppp && ip -o link | grep -q ppp \
        && res T9-04 "PASS each ISP's PPP and routes live only in its own namespace; isp2 reaches ISP1 only via its uplink" || res T9-04 "FAIL (see detail)"
}

t905() {
    ref=$(ip netns exec t4c2 busybox nslookup -type=ns bluewave.test 10.80.0.53 2>&1 | tr '\n' ' ')
    d1=$(dig +norec +noall +authority @10.80.0.53 www.bluewave.test 2>/dev/null | tr -s ' \t' ' ' | tr '\n' ';')
    nx=$(dig +norec @10.80.0.53 www.example.com 2>/dev/null | grep -o "status: [A-Z]*")
    nx2=$(dig @10.65.0.53 www.example.com 2>/dev/null | grep -o "status: [A-Z]*")
    x1=$(look 2 www.bluewave.test 10.65.0.53); x2=$(look 1 www.retronet.test 10.67.0.53)
    echo "T9-05 detail: root referral for www.bluewave.test: $d1 root on example.com: $nx; RetroNet resolver on example.com: $nx2; resolvers: $x1 $x2"
    echo "$d1" | grep -q "bluewave.test.*NS" && [ "$nx" = "status: NXDOMAIN" ] && [ "$nx2" = "status: NXDOMAIN" ] && [ "$x1" = 10.67.0.80 ] && [ "$x2" = 10.65.0.80 ] \
        && res T9-05 "PASS root at 10.80.0.53 delegates both zones; names outside .test are NXDOMAIN" || res T9-05 "FAIL (see detail)"
}

t906() {   # R2 is IOS (Phase 11.4): same steps in IOS syntax; 40 s waits = IOS's 30 s eBGP advertisement interval
    ios "conf t" "ip route 192.0.2.0 255.255.255.0 Null0" "router bgp 64602" "address-family ipv4" "network 192.0.2.0 mask 255.255.255.0" "end" > /dev/null; sleep 40
    a=$(vty T1 "show ip bgp neighbors 10.80.255.6 received-routes json" | grep -c 192.0.2.0); own=$(routes R2 | grep -c 192.0.2.0)
    ios "conf t" "ip prefix-list T9-ANY seq 5 permit 0.0.0.0/0 le 32" "router bgp 64602" "address-family ipv4" \
        "neighbor 10.80.255.5 prefix-list T9-ANY out" "end" "clear ip bgp 10.80.255.5 soft out" > /dev/null; sleep 40
    b=$(vty T1 "show ip bgp neighbors 10.80.255.6 received-routes json" | grep -c 192.0.2.0); t=$(routes T1); r1=$(routes R1)
    ios "conf t" "router bgp 64602" "address-family ipv4" "neighbor 10.80.255.5 prefix-list AS64602-OUT out" "no network 192.0.2.0 mask 255.255.255.0" \
        "exit" "exit" "no ip route 192.0.2.0 255.255.255.0 Null0" "no ip prefix-list T9-ANY" "end" "clear ip bgp 10.80.255.5 soft out" > /dev/null; sleep 40
    c=$(vty T1 "show ip bgp neighbors 10.80.255.6 received-routes json" | grep -c 192.0.2.0); cfg=$(ios "show running-config" | grep -c "192.0.2\|T9-ANY")
    echo "T9-06 detail: R2 table has it: $own; R2 out filter on: T1 received $a; out filter off: T1 received $b, T1 table [$t], R1 table [$r1]; restored: received $c, R2 config mentions 192.0.2: $cfg"
    [ "$own" = 1 ] && [ "$a" = 0 ] && [ "$b" -ge 1 ] && [ "$t" = "$AGG" ] && [ "$r1" = "$AGG" ] && [ "$c" = 0 ] && [ "$cfg" = 0 ] \
        && res T9-06 "PASS 192.0.2.0/24 stopped by R2's out filter, and again by T1's in filter when R2's was opened up; restored" || res T9-06 "FAIL (see detail)"
}

t9n() {
    open=""
    # R2 (IOS) has no container: no default route and pings to the outside fail
    r2=$(ios "show ip route 0.0.0.0" "ping 1.1.1.1 repeat 2 timeout 1" "ping 10.0.2.2 repeat 2 timeout 1")
    echo "T9-N detail: R2 $(echo "$r2" | grep -c 'not in table') of 1 'no default'; pings $(echo "$r2" | grep -o 'Success rate is [0-9]* percent' | tr '\n' ' ')"
    echo "$r2" | grep -q "not in table" && [ "$(echo "$r2" | grep -c 'Success rate is 0 percent')" = 2 ] || open="$open R2"
    # WWW2 (Phase 11.11) is a QEMU guest, not a container: its only NIC must be the GNS3 UDP tunnel on loopback
    # (no user/tap netdev, -net none), and the process may listen on loopback only; its traffic then meets R2's checks
    q=$(ps -eo args | grep "[q]emu-system-i386 -name WWW2")
    ql=$(ss -lntup | grep qemu-system | grep -vc " 127.0.0.1:")
    echo "T9-N detail: WWW2 qemu netdevs: $(echo "$q" | grep -o -- "-netdev [^ ]*" | tr '\n' ' '); -net none: $(echo "$q" | grep -c -- "-net none"); non-loopback sockets: $ql"
    [ -n "$q" ] && echo "$q" | grep -q -- "-net none" && [ "$(echo "$q" | grep -o -- "-netdev [^ ]*" | grep -vc "^-netdev socket,id=gns3-0,udp=127.0.0.1:[0-9]*,localaddr=127.0.0.1:[0-9]*$")" = 0 ] \
        && [ "$ql" = 0 ] || open="$open WWW2-qemu"
    for n in T1 ROOT DNS2; do
        pid=$(docker inspect -f '{{.State.Pid}}' "GNS3.$n.$PROJ")
        for t in 1.1.1.1:80 1.1.1.1:53 10.0.2.2:22 10.0.2.3:53 10.99.0.30:22; do
            nsenter -t "$pid" -n timeout 4 bash -c "exec 3<>/dev/tcp/${t%:*}/${t#*:}" 2>/dev/null && open="$open $n->$t"
        done
        echo "T9-N detail: $n default routes: $(nsenter -t "$pid" -n ip route | grep -c default)"
    done
    [ -z "$open" ] && res T9-N "PASS no new container reaches 1.1.1.1, the QEMU host/DNS or the NOC; WWW2 QEMU has only its GNS3 tunnel" || res T9-N "FAIL open:$open"
}

case "${1:-all}" in
    # cleanup + pkill: clients a killed run left behind
    all) cleanup; pkill -f "/run/t[4]/"; sleep 3; t901; t902; t903; t904; t905; t906; t9n; client_down 1; client_down 2 ;;
    *) "$1" ;;
esac

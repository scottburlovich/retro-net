#!/bin/sh
# T4-01..04: exercise the ISP1 hunt group from inside the NAS VM with scripted PPP clients (no Win98 needed).
# Each client: socat TCP:10.0.2.15:5401 (T4_PORT, Phase 7) <-> pty, and a client pppd on that pty inside its own network namespace
# (t4cN), so client routes never touch the NAS. Credentials: RADIUS lab users t4c1..6 with the password in
# /etc/retro-isp/t4-client.pass (Phase 5); without that file, dialtest from /etc/ppp/chap-secrets (Phases 4, 8).
# Run on the NAS:  sudo sh t4_lines.sh all      (prints PASS/FAIL lines; cleans up after itself)
set -u
R=/run/t4; L=/run/retro-isp/lease; P=/etc/retro-isp/t4-client.pass
mkdir -p "$R"

# Phase 9: T4_USER (user prefix, default t4c) and T4_REMOTE (server name, default retronas) select BlueWave (t4b, bluewave)
cred() { if [ -r "$P" ]; then echo "user ${T4_USER:-t4c}$1 password $(cat "$P")"; else echo "user dialtest"; fi; }
client_up() { # $1 = index, $2 = extra pppd options (a later "password" overrides)
    i=$1; ip netns add "t4c$i" 2>/dev/null
    socat TCP:10.0.2.15:${T4_PORT:-5401} "PTY,link=$R/c$i,raw,echo=0" & echo $! > "$R/socat$i"
    for _ in 1 2 3 4 5 6 7 8 9 10; do [ -e "$R/c$i" ] && break; sleep 0.2; done
    # shellcheck disable=SC2086
    ip netns exec "t4c$i" pppd "$R/c$i" 115200 nodetach noauth $(cred "$i") remotename ${T4_REMOTE:-retronas} local \
        noipdefault nodefaultroute noccp nopersist maxfail 1 lcp-max-configure 30 $2 \
        logfile "$R/pppd$i.log" > /dev/null 2>&1 & echo $! > "$R/pppd$i"
}
client_ip() { ip -n "t4c$1" -4 -o addr show ppp0 2>/dev/null | awk '{print $4}' | cut -d/ -f1; }
wait_ip() { for _ in $(seq 1 ${2:-60}); do a=$(client_ip "$1"); [ -n "$a" ] && { echo "$a"; return 0; }; sleep 1; done; return 1; }
client_down() { kill "$(cat "$R/pppd$1" 2>/dev/null)" "$(cat "$R/socat$1" 2>/dev/null)" 2>/dev/null; sleep 1; ip netns del "t4c$1" 2>/dev/null; rm -f "$R/c$1"; }
leases_held() { n=0; for f in "$L"/10.64.1.*; do [ -e "$f" ] || continue; flock -n "$f" true || n=$((n+1)); done; echo $n; }
nas_pppd() { pgrep -c -f '^/usr/sbin/pppd call retro-line' || true; }
res() { echo "$1: $2"; }

t401() {
    for i in 1 2 3 4; do client_up $i ""; done
    ips=""; ok=1
    for i in 1 2 3 4; do a=$(wait_ip $i 90) || { ok=0; continue; }; ips="$ips $a"
        ip netns exec "t4c$i" ping -c1 -W3 10.64.0.1 > /dev/null || ok=0; done
    uniq=$(echo $ips | tr ' ' '\n' | sort -u | wc -l)
    [ $ok = 1 ] && [ "$uniq" = 4 ] && res T4-01 "PASS 4 sessions:$ips (each pings 10.64.0.1)" || res T4-01 "FAIL ips:$ips ok=$ok"
}
t402() {
    before=$(nas_pppd); client_up 5 ""; sleep 8
    a=$(client_ip 5); after=$(nas_pppd)
    busy=$(journalctl -t retro-lease --since "-1 min" --no-pager | grep -c 'all lines busy')
    [ -z "$a" ] && [ "$after" = "$before" ] && [ "$busy" -ge 1 ] && res T4-02 "PASS 5th call dropped (retro-lease: all lines busy), pppd count $after" \
        || res T4-02 "FAIL 5th ip=$a pppd $before->$after busy=$busy"
    client_down 5
}
t403() {
    # kill -9 the NAS pppd serving client 2, then a new call must get that address back
    a2=$(client_ip 2); pid=$(pgrep -f "pppd call retro-line 10.64.0.1:$a2 ")
    kill -9 $pid; sleep 3; client_down 2
    [ "$(leases_held)" = 3 ] || { res T4-03 "FAIL lease not freed after kill -9 ($(leases_held) held)"; return; }
    client_up 2 ""; b=$(wait_ip 2 90)
    # client EOF: drop client 3's transport, its lease must come back
    kill "$(cat "$R/socat3")"; sleep 6; client_down 3; held_eof=$(leases_held)
    # wrong password on the freed line: CHAP must fail and give the line back
    client_up 6 "password wrong-on-purpose"; sleep 15; held=$(leases_held); client_down 6
    [ "$b" = "$a2" ] && [ "$held_eof" = 3 ] && [ "$held" = 3 ] \
        && res T4-03 "PASS kill -9 freed $a2 (reused), EOF freed a line, bad password gave it back" \
        || res T4-03 "FAIL reuse=$b want $a2, held after badpw=$held, after EOF=$held_eof"
}
t404() {
    for i in 1 2 3 4 5 6; do client_down $i; done; sleep 2
    fail=0
    for c in $(seq 1 20); do client_up 1 ""; wait_ip 1 90 > /dev/null || fail=$((fail+1)); client_down 1; done
    sleep 3; held=$(leases_held); procs=$(nas_pppd); ifs=$(ip -o link show | grep -c ' ppp')
    [ $fail = 0 ] && [ "$held" = 0 ] && [ "$procs" = 0 ] && [ "$ifs" = 0 ] \
        && res T4-04 "PASS 20 cycles, 0 leases held, 0 pppd, 0 ppp ifaces" \
        || res T4-04 "FAIL failures=$fail held=$held pppd=$procs ifaces=$ifs"
}
cleanup() { for i in 1 2 3 4 5 6; do client_down $i; done; }

[ "${T4_LIB:-}" = 1 ] && return 0  # sourced by t5_aaa.sh for the client helpers
case "${1:-}" in
    all) t401; t402; t403; t404; cleanup ;;
    cleanup) cleanup ;;
    *) echo "usage: $0 all | cleanup"; exit 2 ;;
esac

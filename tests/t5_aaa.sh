#!/bin/bash
# T5-03/04/05/07/08/09: RADIUS AAA from inside the NAS VM with the T4 scripted clients (t4_lines.sh helpers).
# Run on the NAS:  sudo DIALTEST_PASS=... bash t5_aaa.sh all   (T5-05 dials as dialtest; password via env, never printed)
# T5-01/02 (radtest, Win98 call) and T5-06 (GNS3 node stop) are driven from the host.
set -u
T4_LIB=1 . /tmp/t4_lines.sh
DB=$(docker ps -q --filter name='^GNS3\.DB\.')
q() { docker exec -i "$DB" su postgres -s /bin/sh -c "psql -d radius -qAt -F' '"; }
last() { echo "SELECT framedipaddress, acctsessiontime, acctinputoctets, acctoutputoctets, coalesce(acctterminatecause,'-'),
  acctstoptime IS NOT NULL, extract(epoch FROM acctupdatetime - acctstarttime)::int FROM radacct WHERE username = '$1'
  ORDER BY radacctid DESC LIMIT 1;" | q; }
open_rows() { echo "SELECT count(*) FROM radacct WHERE acctstoptime IS NULL;" | q; }
drops() { nft list chain inet retro forward | awk '/10.65.1.0\/24/ {for (i=1;i<=NF;i++) if ($i=="packets") print $(i+1)}'; }
nas_log() { journalctl --since "-${2:-10} min" --no-pager -o cat | grep -F "$1" | tail -1; }

t503() {  # one call, 150 s: Start, >=2 interims (lab plan 60 s), Stop; compare with pppd's own byte counts
    client_up 1 ""; a=$(wait_ip 1 90) || { res T5-03 "FAIL no address"; return; }
    ip netns exec t4c1 ping -c 20 -i 0.5 -s 1000 10.64.0.1 >/dev/null
    sleep 70; mid=$(last t4c1); sleep 70; client_down 1; sleep 5
    end=$(last t4c1); pd=$(journalctl --since "-4 min" --no-pager -o cat | grep -E "Sent [0-9]+ bytes, received" | tail -1)
    echo "  mid-call row: $mid"; echo "  final row:    $end"; echo "  pppd:         $pd"
    set -- $end; ip=$1 dur=$2 in=$3 out=$4 cause=$5 stopped=$6
    sent=$(echo "$pd" | sed -E 's/.*Sent ([0-9]+) bytes, received ([0-9]+).*/\1/'); recv=$(echo "$pd" | sed -E 's/.*received ([0-9]+).*/\1/')
    upd_mid=$(echo "$mid" | awk '{print $7}')
    [ "$ip" = "$a" ] && [ "$stopped" = t ] && [ "$dur" -ge 140 ] && [ "$dur" -le 160 ] && [ "${upd_mid:-0}" -ge 60 ] \
      && [ "$in" = "$recv" ] && [ "$out" = "$sent" ] \
      && res T5-03 "PASS ip $ip, ${dur}s, in $in/out $out = pppd received/sent, interim seen mid-call, Stop cause $cause" \
      || res T5-03 "FAIL ip=$ip/$a dur=$dur stopped=$stopped mid-update=${upd_mid}s in=$in/$recv out=$out/$sent"
}
t504() {  # kill -9 leaves the row open; Accounting-On (the boot unit) closes it
    client_up 2 ""; wait_ip 2 90 >/dev/null || { res T5-04 "FAIL no address"; return; }
    a=$(client_ip 2); kill -9 "$(pgrep -f "pppd call retro-line 10.64.0.1:$a ")"; sleep 3; client_down 2
    open1=$(open_rows); systemctl start retro-acct-on; sleep 2; open2=$(open_rows); row=$(last t4c2)
    [ "$open1" -ge 1 ] && [ "$open2" = 0 ] && res T5-04 "PASS open rows after kill -9: $open1, after Accounting-On: 0 ($row)" \
      || res T5-04 "FAIL open after kill: $open1, after Accounting-On: $open2"
}
t505() {  # Simultaneous-Use 1 for dialtest
    client_up 2 "user dialtest password $DIALTEST_PASS"; a=$(wait_ip 2 90)
    client_up 3 "user dialtest password $DIALTEST_PASS"; b=$(wait_ip 3 40); held=$(leases_held)
    ip netns exec t4c2 ping -c1 -W3 10.64.0.1 >/dev/null && first=up || first=down
    client_down 3; client_down 2
    [ -n "$a" ] && [ -z "$b" ] && [ "$first" = up ] && res T5-05 "PASS first $a stays up; second dialtest call refused (leases held during: $held)" \
      || res T5-05 "FAIL first=$a ($first) second=$b"
}
t507() {  # subscribers can't reach the backend LAN; NAS drop counter rises
    client_up 4 ""; wait_ip 4 90 >/dev/null || { res T5-07 "FAIL no address"; return; }
    ip -n t4c4 route add 10.65.0.0/16 dev ppp0   # scripted clients only route to 10.64.0.1 (nodefaultroute)
    d0=$(drops)
    ip netns exec t4c4 bash -c 'echo x > /dev/udp/10.65.1.12/1812; echo x > /dev/udp/10.65.1.12/1813' 2>/dev/null
    ip netns exec t4c4 timeout 4 bash -c 'exec 3<>/dev/tcp/10.65.1.54/5432' 2>/dev/null && pg=OPEN || pg=blocked
    ip netns exec t4c4 ping -c1 -W2 10.65.1.12 >/dev/null && png=OPEN || png=blocked
    ip netns exec t4c4 ping -c1 -W2 10.65.0.53 >/dev/null && svc=up || svc=down   # positive control: service LAN
    d1=$(drops); client_down 4
    [ "$pg" = blocked ] && [ "$png" = blocked ] && [ "$svc" = up ] && [ "$d1" -gt "$d0" ] \
      && res T5-07 "PASS 5432/tcp $pg, ping AAA $png, 1812/1813 udp sent; drop counter $d0 -> $d1; DNS .53 reachable (control)" \
      || res T5-07 "FAIL pg=$pg ping=$png control=$svc drops $d0->$d1"
}
t508() {  # Session-Timeout from the t60 plan
    ispctl plan t4c5 t60 >/dev/null; client_up 5 ""; wait_ip 5 90 >/dev/null || { ispctl plan t4c5 lab >/dev/null; res T5-08 "FAIL no address"; return; }
    t0=$(date +%s); for _ in $(seq 120); do [ -z "$(client_ip 5)" ] && break; sleep 1; done; t=$(( $(date +%s) - t0 ))
    sleep 3; client_down 5; ispctl plan t4c5 lab >/dev/null; row=$(last t4c5)
    set -- $row
    [ "$t" -ge 55 ] && [ "$t" -le 65 ] && [ "$5" = Session-Timeout ] && res T5-08 "PASS call ended after ${t}s (pppd ${2}s), Stop cause $5" \
      || res T5-08 "FAIL ended after ${t}s, row: $row"
}
t509() {  # ispctl sessions agrees with live pppd sessions and leases
    for i in 1 2 3 4; do client_up $i ""; done; for i in 1 2 3 4; do wait_ip $i 90 >/dev/null; done; sleep 3
    s=$(ispctl sessions | awk -F'|' 'NR>2 && $2 ~ /10\.64/ {gsub(/ /,"",$2); print $2}' | sort | tr '\n' ' ')
    l=$(for i in 1 2 3 4; do client_ip $i; done | sort | tr '\n' ' '); n=$(nas_pppd); h=$(leases_held)
    for i in 1 2 3 4; do client_down $i; done
    [ "$s" = "$l" ] && [ "$h" = 4 ] && res T5-09 "PASS ispctl sessions [$s] = client addresses; leases $h; NAS pppd procs $n (2 per call)" \
      || res T5-09 "FAIL ispctl [$s] clients [$l] leases $h pppd $n"
}
case "${1:-}" in
    all) t503; t504; t505; t507; t508; t509; cleanup ;;
    t50[345789]) "$1"; cleanup ;;
    *) echo "usage: $0 all | t503..t509"; exit 2 ;;
esac

#!/bin/sh
# Phase 11.2 tests from inside the NAS VM: online signup (guest account -> signup page only -> new customer dials in).
# stdin: local/secrets/signup.env (SIGNUP_PASS=...), never echoed. Scripted clients: 3 = guest, 4 = the new customer.
# Run:  labctl test t11-signup   (copies t4_lines.sh and this file to /tmp, feeds signup.env on stdin)
set -u
T4_LIB=1; . /tmp/t4_lines.sh
read -r line; SP=${line#SIGNUP_PASS=}
DB=$(docker ps -q --filter name='^GNS3\.DB\.' | head -1)
q() { docker exec -i "$DB" su postgres -s /bin/sh -c "psql -d radius -Atq"; }
U=su$(head -c3 /dev/urandom | od -An -tx1 | tr -d ' \n'); PW=$(head -c6 /dev/urandom | od -An -tx1 | tr -d ' \n')
inset() { nft list set inet retro signup_guests | grep -c "$1"; }
drops() { nft list counter inet retro guest_drop | awk '/packets/{print $2}'; }
post() { ip netns exec t4c3 busybox wget -q -T 30 -O - --post-data "$1" http://10.64.0.1/cgi-bin/signup 2>/dev/null; }
FORM="name=Sam+Signup&address=44+Modem+Lane&phone=312-555-0188"   # + plan per request (the CGI takes the first value)
fail=0; ok() { echo "  ok: $*"; }; bad() { echo "  FAIL: $*"; fail=1; }

cleanup; pkill -f "/run/t[4]/"; sleep 2
# 1. guest call: signup page only
client_up 3 "user signup password $SP" > /dev/null; g=$(wait_ip 3 90) || { res T11-2 "FAIL guest call got no address"; exit 1; }
ip -n t4c3 route add 10.65.0.0/16 dev ppp0; sleep 2
[ "$(inset "$g")" = 1 ] && ok "guest $g in signup_guests" || bad "guest $g not in the set"
ip netns exec t4c3 busybox wget -q -T 10 -O - http://10.64.0.1/signup.html | grep -q "Join RetroNet" && ok "signup page loads" || bad "signup page"
d0=$(drops); ip netns exec t4c3 busybox wget -q -T 5 -O /dev/null http://10.65.0.80/ 2>/dev/null && bad "guest reached www" || ok "guest can't reach www.retronet.test"
[ "$(drops)" -gt "$d0" ] && ok "guest_drop counter $d0 -> $(drops)" || bad "guest_drop counter did not move"
# 2. bad input: rejected, nothing created
before=$(echo "SELECT count(*) FROM noc_customer" | q)
post "name=x%27%3B+DROP+TABLE+radcheck%3B--&address=1+Lab+Way&phone=312-555-0188&username=$U&password=$PW&plan=hobbyist" && bad "bad name accepted" || ok "quote in name rejected (400)"
post "$FORM&username=$U&password=$PW&plan=lab" > /dev/null && bad "plan lab accepted" || ok "plan lab rejected"
post "$FORM&username=signup&password=$PW&plan=hobbyist" > /dev/null && bad "reserved name accepted" || ok "reserved name 'signup' refused"
[ "$(echo "SELECT count(*) FROM noc_customer" | q)" = "$before" ] && ok "no customer created by bad requests" || bad "a bad request created a customer"
# 3. good signup
r=$(post "$FORM&username=$U&password=$PW&plan=hobbyist"); echo "$r" | grep -q "Welcome to RetroNet" && ok "signup $U accepted" || bad "signup failed: $(echo "$r" | head -c 200)"
post "$FORM&username=$U&password=$PW&plan=unlimited" > /dev/null && bad "duplicate accepted" || ok "duplicate user name refused (409)"
row=$(echo "SELECT c.name, c.phone, a.plan, a.mailbox, a.webspace FROM noc_account a JOIN noc_customer c ON c.id = a.customer_id WHERE a.username = '$U'" | q)
[ -n "$row" ] && ok "NOC customer: $row" || bad "no NOC customer row"
# 4. guest hangs up: out of the set
client_down 3; sleep 3; [ "$(inset "$g")" = 0 ] && ok "guest address left the set at hang-up" || bad "guest address still in the set"
# 5. the new customer dials in: full access, hobbyist = v34, web space within ~90 s
client_up 4 "user $U password $PW" > /dev/null; c=$(wait_ip 4 90) && ok "$U connected as $c" || bad "$U could not dial in"
ip -n t4c4 route add 10.65.0.0/16 dev ppp0 2>/dev/null; sleep 2
i=$(ip -o addr | awk -v p="peer $c/" 'index($0,p){print $2}')
[ "$(awk '$1=="Filter-Id"{print $2}' "/var/run/radattr.$i" 2>/dev/null)" = v34 ] && ok "hobbyist plan: Filter-Id v34" || bad "no v34 profile"
[ "$(inset "$c")" = 0 ] && ok "customer not in the guest set" || bad "customer restricted"
ip netns exec t4c4 busybox wget -q -T 10 -O - http://10.65.0.80/ | grep -q "<TITLE>RetroNet" && ok "customer loads www.retronet.test" || bad "customer can't load www"
web=""; for _ in $(seq 1 30); do ip netns exec t4c4 busybox wget -q -T 5 -O - "http://10.65.0.80/~$U/" 2>/dev/null | grep -q "$U" && { web=y; break; }; sleep 5; done
[ -n "$web" ] && ok "~$U home page provisioned" || bad "no ~$U page after 150 s"
client_down 4
# 6. kill -9 of a guest call: retro-cdr frees the address
client_up 3 "user signup password $SP" > /dev/null; g=$(wait_ip 3 90); sleep 2; pid=$(cut -d' ' -f2 "/run/retro-isp/session/$g")
kill -9 "$pid"; sleep 4; client_down 3; sleep 2
[ "$(inset "$g")" = 0 ] && ok "after kill -9 the guest address is out of the set" || bad "kill -9 left $g in the set"
# test data: remove the customer (the CDR and syslog keep the record)
ispctl del "$U" > /dev/null
echo "DELETE FROM noc_account WHERE username = '$U'; DELETE FROM noc_customer WHERE phone = '312-555-0188' AND name = 'Sam Signup' AND NOT EXISTS (SELECT 1 FROM noc_account WHERE customer_id = noc_customer.id); DELETE FROM noc_provisionjob WHERE username = '$U';" | q > /dev/null
[ $fail = 0 ] && res T11-2 "PASS guest limited to the signup page; bad input refused; signup made a NOC customer who dialled in (v34) and got a ~page; guest set cleaned at hang-up and after kill -9" \
    || res T11-2 "FAIL (see the lines above)"

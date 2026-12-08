#!/bin/sh
# Phase 11.9 test from inside the NAS VM: the abuse desk. A throwaway customer (made through the signup spool) dials in
# on scripted client t4c2 and spams Usenet; a synthetic BlueWave reader mails abuse@; retro-abuse.timer must turn each
# complaint into an open NOC ticket linked to that customer (posting-host -> radacct -> account) within 150 s.
# Run: labctl test t11-abuse
set -u
T4_LIB=1; . /tmp/t4_lines.sh
DB=$(docker ps -q --filter name='^GNS3\.DB\.' | head -1); MC=$(docker ps -q --filter name='^GNS3\.MAIL\.' | head -1)
SH=$(docker ps -q --filter name='^GNS3\.SHELL\.' | head -1)
q() { docker exec -i "$DB" su postgres -s /bin/sh -c "psql -d radius -Atq"; }
U=ab$(head -c3 /dev/urandom | od -An -tx1 | tr -d ' \n'); PW=$(head -c6 /dev/urandom | od -An -tx1 | tr -d ' \n')
fail=0; ok() { echo "  ok: $*"; }; bad() { echo "  FAIL: $*"; fail=1; }
TK="FROM noc_ticket t JOIN noc_account a ON a.customer_id = t.customer_id WHERE a.username = '$U' AND t.subject LIKE 'abuse:%'"
cleanup; pkill -f "/run/t[4]/"; sleep 2
retro-abuse --complain > /dev/null   # mark spam already on the server as reported, so only this run's posts count

rid=$(head -c8 /dev/urandom | od -An -tx1 | tr -d ' \n')
printf '{"name": "Rich Quick", "address": "1 Pyramid Way", "phone": "312-555-0166", "username": "%s", "password": "%s", "plan": "unlimited"}' "$U" "$PW" \
    > /var/spool/retro-signup/$rid.req
for _ in $(seq 1 20); do [ -f /var/spool/retro-signup/$rid.done ] && break; sleep 1; done
grep -q '"ok": true' /var/spool/retro-signup/$rid.done 2>/dev/null && ok "customer $U created" || bad "signup spool: $(cat /var/spool/retro-signup/$rid.done 2>/dev/null)"

client_up 2 "user $U password $PW" > /dev/null; a=$(wait_ip 2 90) && ok "spammer $U online as $a" || bad "no address"
ip -n t4c2 route add 10.65.0.0/16 dev ppp0 2>/dev/null
ip netns exec t4c2 /usr/local/sbin/retro-abuse --chatter 2 && ip netns exec t4c2 /usr/local/sbin/retro-abuse --spam 3 \
    && ok "subscriber posted 2 ordinary and 3 spam articles" || bad "posting failed"
sleep 3
c=$(retro-abuse --complain); echo "    | $c"
[ "$c" = "mailed 3 complaints to abuse@retronet.test" ] && ok "3 complaints mailed to abuse@" || bad "complaints: $c"
n=0; for i in $(seq 1 30); do n=$(echo "SELECT count(*) $TK" | q); [ "$n" -ge 3 ] && break; sleep 5; done
[ "$n" = 3 ] && ok "3 open tickets linked to customer $U after $((i * 5)) s" || bad "$n tickets for $U after 150 s"
echo "SELECT t.id, t.status, t.subject $TK" | q | sed 's/^/    | /'
note=$(echo "SELECT n.text FROM noc_ticketnote n JOIN noc_ticket t ON t.id = n.ticket_id JOIN noc_account a ON a.customer_id = t.customer_id WHERE a.username = '$U' LIMIT 1" | q)
echo "$note" | grep -q "Resolved: $a at .* -> $U" && ok "note: $(echo "$note" | grep Resolved:)" || bad "note lacks the resolution"
echo "$note" | grep -q "Injection-Info: .*posting-host=\"$a\"" && ok "note quotes the article headers" || bad "no headers in the note"
left=$(docker exec "$MC" sh -c 'ls /root/Maildir/new | wc -l'); [ "$left" = 0 ] && ok "abuse@ inbox drained (messages in cur/)" || bad "$left messages left in new/"
journalctl -t retro-abuse --since "-5 min" --no-pager | tail -3 | sed 's/^/    | /'
client_down 2
# test data: tickets, customer, accounts (the CDR, syslog and news spool keep the record)
echo "DELETE FROM noc_ticketnote WHERE ticket_id IN (SELECT t.id $TK); DELETE FROM noc_ticket WHERE id IN (SELECT t.id $TK);" | q > /dev/null
ispctl del "$U" > /dev/null
echo "DELETE FROM noc_account WHERE username = '$U'; DELETE FROM noc_customer WHERE name = 'Rich Quick' AND NOT EXISTS (SELECT 1 FROM noc_account WHERE customer_id = noc_customer.id); DELETE FROM noc_provisionjob WHERE username = '$U';" | q > /dev/null
docker exec "$SH" deluser --remove-home "$U" 2>/dev/null; rm -f /var/spool/retro-signup/$rid.done
[ $fail = 0 ] && res T11-9 "PASS a dialled-in customer's Usenet spam drew 3 complaints to abuse@, which became 3 open NOC tickets linked to that customer" \
    || res T11-9 "FAIL (see the lines above)"

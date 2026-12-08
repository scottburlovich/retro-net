#!/bin/sh
# Phase 11.3 test from inside the NAS VM: shell.retronet.test. A throwaway customer is made through the signup spool
# (retro-signup), retro-provision gives it a shell login, and a scripted subscriber (t4c2) telnets in, runs lynx and
# checks that the backend (DB 10.65.1.54:5432, AAA 10.65.1.12) and the NOC (10.99.0.30) are closed from the shell.
# Run: labctl test t11-shell
set -u
T4_LIB=1; . /tmp/t4_lines.sh
DB=$(docker ps -q --filter name='^GNS3\.DB\.' | head -1); SH=$(docker ps -q --filter name='^GNS3\.SHELL\.' | head -1)
q() { docker exec -i "$DB" su postgres -s /bin/sh -c "psql -d radius -Atq"; }
U=sh$(head -c3 /dev/urandom | od -An -tx1 | tr -d ' \n'); PW=$(head -c6 /dev/urandom | od -An -tx1 | tr -d ' \n')
fail=0; ok() { echo "  ok: $*"; }; bad() { echo "  FAIL: $*"; fail=1; }
cleanup; pkill -f "/run/t[4]/"; sleep 2

rid=$(head -c8 /dev/urandom | od -An -tx1 | tr -d ' \n')
printf '{"name": "Shelly Test", "address": "23 Telnet Rd", "phone": "312-555-0123", "username": "%s", "password": "%s", "plan": "unlimited"}' "$U" "$PW" \
    > /var/spool/retro-signup/$rid.req
for _ in $(seq 1 20); do [ -f /var/spool/retro-signup/$rid.done ] && break; sleep 1; done
grep -q '"ok": true' /var/spool/retro-signup/$rid.done 2>/dev/null && ok "customer $U created" || bad "signup spool: $(cat /var/spool/retro-signup/$rid.done 2>/dev/null)"
for _ in $(seq 1 30); do docker exec "$SH" id "$U" > /dev/null 2>&1 && break; sleep 5; done
docker exec "$SH" id "$U" > /dev/null 2>&1 && ok "retro-provision made the shell account" || bad "no shell account after 150 s"

client_up 2 "" > /dev/null; a=$(wait_ip 2 90) && ok "subscriber t4c2 online ($a)" || bad "t4c2 no address"
ip -n t4c2 route replace default dev ppp0
out=$(U="$U" PW="$PW" ip netns exec t4c2 python3 -I - <<'PY'
import os, socket, time
s = socket.create_connection(("10.65.0.23", 23), 10); s.settimeout(15); buf = b""
def read_until(*marks):
    global buf
    while not any(m in buf for m in marks):
        d = s.recv(4096)
        if not d:
            break
        out = b""; i = 0
        while i < len(d):  # telnet options: refuse everything (IAC DO x -> WONT x, IAC WILL x -> DONT x)
            if d[i] == 255 and i + 2 < len(d) and d[i + 1] in (251, 252, 253, 254):
                s.sendall(bytes([255, 254 if d[i + 1] in (251, 252) else 252, d[i + 2]])); i += 3
            else:
                out += d[i:i + 1]; i += 1
        buf += out
    t = buf.decode("latin-1", "replace"); buf = b""; return t
print(read_until(b"login: "), end="")
s.sendall(os.environ["U"].encode() + b"\r\n"); read_until(b"assword: ")
s.sendall(os.environ["PW"].encode() + b"\r\n"); print(read_until(b"$ "), end="")
cmds = ("id -un; for b in lynx alpine irssi; do command -v $b; done; cat ~/.pinerc | head -3; "
        "lynx -dump http://www.retronet.test/ | head -4; "
        "for t in 10.65.1.54:5432 10.65.1.12:22 10.99.0.30:22 10.65.0.25:25; do "
        "nc -w 3 ${t%:*} ${t#*:} </dev/null >/dev/null 2>&1 && echo \"open $t\" || echo \"closed $t\"; done; ip route add 10.65.1.0/24 dev eth0 2>&1 | head -1; echo END-OF-\"\"TEST")   # quoted: the echoed command line doesn't match the marker
s.sendall(cmds.encode() + b"\r\n"); print(read_until(b"END-OF-TEST\r\n", b"END-OF-TEST\n"), end="")
s.sendall(b"exit\r\n")
PY
)
echo "$out" | sed 's/^/    | /' | tr -d '\r'
echo "$out" | grep -q "Welcome to shell.retronet.test" && ok "motd shown" || bad "no motd"
echo "$out" | grep -qx "$U" 2>/dev/null || echo "$out" | tr -d '\r' | grep -qx "$U" && ok "logged in as $U" || bad "login failed"
for b in lynx alpine irssi; do echo "$out" | grep -q "/usr/bin/$b" && ok "$b installed" || bad "$b missing"; done
echo "$out" | grep -q "inbox-path={mail.retronet.test/user=$U}INBOX" && ok "pine set up for IMAP" || bad "no .pinerc"
echo "$out" | grep -q "RetroNet Home Page" && ok "lynx renders www.retronet.test" || bad "lynx failed"
echo "$out" | grep -q "closed 10.65.1.54:5432" && echo "$out" | grep -q "closed 10.65.1.12:22" && echo "$out" | grep -q "closed 10.99.0.30:22" \
    && ok "backend and NOC closed from the shell" || bad "backend or NOC reachable"
echo "$out" | grep -q "open 10.65.0.25:25" && ok "mail server reachable from the shell" || bad "SMTP not reachable"
echo "$out" | grep -qi "permitted\|not allowed\|denied" && ok "a shell user can't change routes" || bad "route change not refused"
client_down 2
ispctl del "$U" > /dev/null
echo "DELETE FROM noc_account WHERE username = '$U'; DELETE FROM noc_customer WHERE name = 'Shelly Test' AND NOT EXISTS (SELECT 1 FROM noc_account WHERE customer_id = noc_customer.id); DELETE FROM noc_provisionjob WHERE username = '$U';" | q > /dev/null
docker exec "$SH" deluser --remove-home "$U" 2>/dev/null; rm -f /var/spool/retro-signup/$rid.done
[ $fail = 0 ] && res T11-3 "PASS telnet login with the RADIUS password, motd, lynx/alpine/irssi, pine on IMAP; backend and NOC closed; routes locked" \
    || res T11-3 "FAIL (see the lines above)"

#!/bin/sh
# snmpd (read-only, NOC only: /etc/frr/snmpd.conf from local/secrets/r1-snmpd.conf), then FRR's own start script.
[ -r /etc/frr/snmpd.conf ] && snmpd -C -c /etc/frr/snmpd.conf -Lsd
exec /usr/lib/frr/docker-start

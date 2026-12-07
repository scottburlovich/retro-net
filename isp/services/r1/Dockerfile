# retro-r1: the pinned FRR image plus net-snmp, so the NOC can graph R1's interfaces (Phase 10). Same digest as before.
ARG BASE
FROM ${BASE}
RUN apk add --no-cache net-snmp
COPY start.sh /usr/local/bin/retro-start
CMD ["/usr/local/bin/retro-start"]

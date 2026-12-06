# retro-dns: authoritative-only resolver for retronet.test (no forwarders). Config is mounted by the GNS3 topology.
ARG ALPINE=alpine:latest
FROM ${ALPINE}
RUN apk add --no-cache unbound drill
CMD ["unbound", "-d", "-c", "/etc/unbound/unbound.conf"]

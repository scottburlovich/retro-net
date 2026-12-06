# retro-irc: ngircd on the pinned Alpine digest. Config mounted by the GNS3 topology.
ARG BASE
FROM ${BASE}
RUN apk add --no-cache ngircd
CMD ["ngircd", "-n", "-f", "/etc/ngircd/ngircd.conf"]

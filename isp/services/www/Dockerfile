# retro-www: nginx (pinned stable-alpine digest) + vsftpd for personal pages. Configs/users mounted by the GNS3 topology.
ARG BASE
FROM ${BASE}
RUN apk add --no-cache vsftpd
COPY start.sh /usr/local/bin/retro-start
CMD ["/usr/local/bin/retro-start"]

# retro-shell (Phase 11.3): shell.retronet.test, a 1998-style Unix shell box reached by telnet (plaintext, lab only).
# busybox telnetd + login; lynx, alpine (pine's successor), irssi. Accounts come from retro-provision on the NAS.
ARG BASE
FROM ${BASE}
RUN apk add --no-cache busybox-extras lynx alpine irssi
COPY start.sh /usr/local/bin/retro-start
CMD ["/usr/local/bin/retro-start"]

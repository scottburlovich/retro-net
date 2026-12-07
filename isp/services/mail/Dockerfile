# retro-mail: Postfix (internal SMTP, never relays) + Dovecot (POP3/IMAP, plaintext, lab only) on the pinned Alpine digest.
# Phase 10: the pgsql drivers, so NOC-created mailboxes are looked up in retro-db (no provisioning job).
ARG BASE
FROM ${BASE}
RUN apk add --no-cache postfix postfix-pgsql dovecot dovecot-pop3d dovecot-pgsql
COPY start.sh /usr/local/bin/retro-start
CMD ["/usr/local/bin/retro-start"]

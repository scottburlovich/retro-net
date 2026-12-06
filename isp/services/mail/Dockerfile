# retro-mail: Postfix (internal SMTP, never relays) + Dovecot (POP3/IMAP, plaintext, lab only) on the pinned Alpine digest.
ARG BASE
FROM ${BASE}
RUN apk add --no-cache postfix dovecot dovecot-pop3d
COPY start.sh /usr/local/bin/retro-start
CMD ["/usr/local/bin/retro-start"]

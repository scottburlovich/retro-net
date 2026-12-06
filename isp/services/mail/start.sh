#!/bin/sh
# Lab users from /etc/retro/users (user:password), configs from /etc/retro; then Postfix (daemon) + Dovecot (foreground).
set -e
chown root:root /etc/retro/users && chmod 600 /etc/retro/users   # holds passwords
uid=2001; : > /etc/dovecot/users
while IFS=: read -r u p; do
  [ -n "$u" ] || continue
  id "$u" >/dev/null 2>&1 || adduser -D -u $uid -h /home/$u -s /sbin/nologin "$u"
  mkdir -p /home/$u/Maildir/cur /home/$u/Maildir/new /home/$u/Maildir/tmp && chown -R $u:$u /home/$u
  echo "$u:{PLAIN}$p:$uid:$uid::/home/$u" >> /etc/dovecot/users
  uid=$((uid+1))
done < /etc/retro/users
chmod 640 /etc/dovecot/users; chown root:dovecot /etc/dovecot/users
cp /etc/retro/main.cf /etc/postfix/main.cf
cp /etc/retro/dovecot.conf /etc/dovecot/dovecot.conf
newaliases
postfix start
exec dovecot -F

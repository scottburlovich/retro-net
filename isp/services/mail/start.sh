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
# Phase 10: NOC accounts (noc_account.mailbox) from retro-db; DB_PASS from /etc/retro/radius.env, never in the image
if [ -r /etc/retro/radius.env ]; then
  . /etc/retro/radius.env
  Q="FROM noc_account a JOIN radcheck c ON c.username = a.username AND c.attribute = 'Cleartext-Password'"
  W="a.mailbox AND a.active AND NOT EXISTS (SELECT 1 FROM radcheck d WHERE d.username = a.username AND d.attribute = 'Auth-Type' AND d.value = 'Reject')"
  umask 027
  printf 'hosts = 10.65.1.54\nuser = radius\npassword = %s\ndbname = radius\nquery = SELECT a.username || %s %s WHERE a.username = %s AND %s\n' \
    "$DB_PASS" "'/Maildir/'" "$Q" "'%u'" "$W" > /etc/postfix/pgsql-mailbox.cf
  chgrp postfix /etc/postfix/pgsql-mailbox.cf
  cat >> /etc/dovecot/dovecot.conf <<EOD
sql_driver = pgsql
pgsql 10.65.1.54 {
  parameters {
    dbname = radius
    user = radius
    password = $DB_PASS
  }
}
passdb sql {
  query = SELECT a.username AS "user", '{PLAIN}' || c.value AS password $Q WHERE a.username = '%{user}' AND $W
}
userdb static {
  fields {
    uid = vmail
    gid = $(id -g vmail)
    home = /var/vmail/%{user}
  }
}
EOD
  umask 022
  mkdir -p /var/vmail && chown vmail:"$(id -g vmail)" /var/vmail   # Alpine's vmail has no group of its own
  postconf -e "virtual_uid_maps = static:$(id -u vmail)" "virtual_gid_maps = static:$(id -g vmail)" "virtual_minimum_uid = $(id -u vmail)"
fi
newaliases
postfix start
exec dovecot -F

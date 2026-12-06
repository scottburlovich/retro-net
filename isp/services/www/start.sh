#!/bin/sh
# Create lab users from /etc/retro/users (user:password per line, uid from 2001), then run vsftpd + nginx.
set -e
chown root:root /etc/retro/users && chmod 600 /etc/retro/users   # holds passwords
uid=2001
while IFS=: read -r u p; do
  [ -n "$u" ] || continue
  id "$u" >/dev/null 2>&1 || adduser -D -u $uid -h /home/$u -s /sbin/nologin "$u"
  echo "$u:$p" | chpasswd >/dev/null 2>&1
  mkdir -p /home/$u/public_html && chown $u:$u /home/$u /home/$u/public_html && chmod 755 /home/$u /home/$u/public_html
  uid=$((uid+1))
done < /etc/retro/users
grep -qx /sbin/nologin /etc/shells || echo /sbin/nologin >> /etc/shells   # vsftpd's PAM-less check
install -o root -g root -m 600 /etc/retro/vsftpd.conf /etc/vsftpd/vsftpd.conf   # vsftpd refuses non-root-owned config
vsftpd /etc/vsftpd/vsftpd.conf &
exec nginx -g 'daemon off;'

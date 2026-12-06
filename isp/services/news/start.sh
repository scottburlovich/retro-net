#!/bin/sh
# INN for news.retronet.test: lab readers.conf from /etc/retro, local groups retronet.*; keep the container in the foreground.
set -e
cp /etc/retro/readers.conf /etc/news/readers.conf
sed -i -e 's/^#*\s*domain:.*/domain:                 retronet.test/' \
       -e 's/^#*\s*pathhost:.*/pathhost:               news.retronet.test/' \
       -e 's/^#*\s*organization:.*/organization:           "RetroNet Online Services"/' /etc/news/inn.conf
grep -q '^domain:' /etc/news/inn.conf || echo 'domain: retronet.test' >> /etc/news/inn.conf
grep -q '^pathhost:' /etc/news/inn.conf || echo 'pathhost: news.retronet.test' >> /etc/news/inn.conf
chown -R news:news /var/spool/news /var/lib/news /var/log/news /run/news 2>/dev/null || true
su news -s /bin/sh -c /usr/lib/news/bin/rc.news
sleep 3
for g in retronet.announce retronet.general retronet.test; do
  grep -q "^$g " /var/lib/news/active || su news -s /bin/sh -c "/usr/lib/news/bin/ctlinnd newgroup $g y retronet"
done
exec tail -F /var/log/news/news.notice

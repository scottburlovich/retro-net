#!/bin/sh
# retro-db: lab pg_hba from /etc/retro, listen on the backend LAN, ensure role+db "radius" (password from /etc/retro/radius.env).
set -e
. /etc/retro/radius.env
C=/etc/postgresql/17/main
cp /etc/retro/pg_hba.conf $C/pg_hba.conf
sed -i "s/^#*listen_addresses.*/listen_addresses = '*'/" $C/postgresql.conf
chown -R postgres:postgres /var/lib/postgresql /var/run/postgresql 2>/dev/null || mkdir -p /var/run/postgresql
chown postgres:postgres /var/run/postgresql
# a container restart after an unclean stop leaves postmaster.pid; its PID can belong to another process in the new
# PID namespace, and postgres then refuses to start. Nothing else runs postgres here at container start.
rm -f /var/lib/postgresql/17/main/postmaster.pid
su postgres -s /bin/sh -c "/usr/lib/postgresql/17/bin/postgres -D /var/lib/postgresql/17/main -c config_file=$C/postgresql.conf" &
PG=$!
trap 'kill -INT $PG; wait $PG; exit 0' TERM INT   # docker stop: fast clean shutdown (postgres was never signalled)
until su postgres -s /bin/sh -c "psql -qAtc 'select 1'" >/dev/null 2>&1; do sleep 1; done
su postgres -s /bin/sh -c "psql -qAtc \"select 1 from pg_roles where rolname='radius'\"" | grep -q 1 \
  || su postgres -s /bin/sh -c "psql -qc \"create role radius login password '$DB_PASS'\""
su postgres -s /bin/sh -c "psql -qAtc \"select 1 from pg_database where datname='radius'\"" | grep -q 1 \
  || su postgres -s /bin/sh -c "createdb -O radius radius"
echo "retro-db ready"
wait $PG

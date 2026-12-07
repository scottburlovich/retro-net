#!/bin/sh
# retro-aaa: render clients.conf and the sql module from /etc/retro/radius.env, apply the schema/plans/seed users
# to retro-db (10.65.1.54), then run FreeRADIUS in the foreground. Site: /etc/retro/site-default.
set -e
. /etc/retro/radius.env
R=/etc/freeradius/3.0
cat > $R/clients.conf <<EOC
client retronas1 {
	ipaddr = 10.64.255.1
	secret = $RADIUS_SECRET
	shortname = retronas1
	nas_type = other
}
# Phase 10: the NOC's radtest check (Access-Request only; it never sends accounting)
client noc {
	ipaddr = 10.99.0.30
	secret = $RADIUS_SECRET
	shortname = noc
}
EOC
cat > $R/mods-available/sql <<EOC
sql {
	dialect = "postgresql"
	driver = "rlm_sql_\${dialect}"
	server = "10.65.1.54"
	port = 5432
	login = "radius"
	password = "$DB_PASS"
	radius_db = "radius"
	acct_table1 = "radacct"
	acct_table2 = "radacct"
	postauth_table = "radpostauth"
	authcheck_table = "radcheck"
	groupcheck_table = "radgroupcheck"
	authreply_table = "radreply"
	groupreply_table = "radgroupreply"
	usergroup_table = "radusergroup"
	delete_stale_sessions = yes
	read_groups = yes
	read_clients = no
	client_table = "nas"
	group_attribute = "SQL-Group"
	pool {
		start = 0
		min = 0
		max = 4
		spare = 1
		uses = 0
		retry_delay = 5
		lifetime = 0
		idle_timeout = 60
	}
	\$INCLUDE \${modconfdir}/\${.:name}/main/\${dialect}/queries.conf
}
EOC
chmod 640 $R/clients.conf $R/mods-available/sql; chgrp freerad $R/clients.conf $R/mods-available/sql
cp /etc/retro/site-default $R/sites-available/default
rm -f $R/sites-enabled/inner-tunnel $R/mods-enabled/eap   # no EAP in a 1999 ISP
ln -sf ../mods-available/sql $R/mods-enabled/sql
ln -sf ../mods-available/sqlcounter $R/mods-enabled/sqlcounter
sed -i 's/${modules.sql.dialect}/postgresql/' $R/mods-available/sqlcounter   # reference fails to resolve (3.2.7)
export PGPASSWORD="$DB_PASS"; Q="psql -h 10.65.1.54 -U radius -d radius -v ON_ERROR_STOP=1 -q"
until $Q -c 'select 1' >/dev/null 2>&1; do echo "waiting for retro-db"; sleep 3; done
$Q -Atc "select 1 from pg_tables where tablename='radcheck'" | grep -q 1 || $Q -f $R/mods-config/sql/main/postgresql/schema.sql
$Q -f /etc/retro/plans.sql
[ -f /etc/retro/users.sql ] && $Q -f /etc/retro/users.sql
unset PGPASSWORD
freeradius -C
exec freeradius -f -l stdout

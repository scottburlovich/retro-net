"""Write an Account into FreeRADIUS's tables (same rows ispctl writes): password, plan group, Reject when disabled."""
from django.db import connection, transaction

def sync(account, password=None):
    u = account.username
    blocked = not account.active or account.customer.status != "active"
    with transaction.atomic(), connection.cursor() as c:
        if password:
            c.execute("DELETE FROM radcheck WHERE username = %s AND attribute = 'Cleartext-Password'", [u])
            c.execute("INSERT INTO radcheck (username, attribute, op, value) VALUES (%s, 'Cleartext-Password', ':=', %s)", [u, password])
        c.execute("DELETE FROM radusergroup WHERE username = %s", [u])
        c.execute("INSERT INTO radusergroup (username, groupname, priority) VALUES (%s, %s, 1)", [u, account.plan])
        c.execute("DELETE FROM radcheck WHERE username = %s AND attribute = 'Auth-Type'", [u])
        if blocked:
            c.execute("INSERT INTO radcheck (username, attribute, op, value) VALUES (%s, 'Auth-Type', ':=', 'Reject')", [u])

def remove(username):
    with transaction.atomic(), connection.cursor() as c:
        c.execute("DELETE FROM radcheck WHERE username = %s", [username])
        c.execute("DELETE FROM radusergroup WHERE username = %s", [username])

def rows(sql, args=()):
    with connection.cursor() as c:
        c.execute(sql, args)
        cols = [d[0] for d in c.description]
        return [dict(zip(cols, r)) for r in c.fetchall()]

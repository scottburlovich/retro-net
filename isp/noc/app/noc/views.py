"""NOC pages beyond Django's admin: portal, who's online + kick, billing + invoice, log search, top talkers."""
import re, subprocess
from collections import deque
from datetime import date, datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal
from django.conf import settings
from django.contrib.admin.models import CHANGE, LogEntry
from django.contrib.auth.decorators import login_required
from django.contrib.contenttypes.models import ContentType
from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST
from . import billing
from .models import Account
from .radius import rows

EXT = "1.3.6.1.4.1.8072.1.3.2"  # NET-SNMP-EXTEND-MIB::nsExtendObjects

def ext_oid(table, name):
    return f"{EXT}.{table}.{len(name)}." + ".".join(str(ord(c)) for c in name)

def snmp(cmd, oid):
    r = subprocess.run([cmd, "-v2c", "-c", settings.SNMP_COMMUNITY, "-Oqv", "-t", "2", "-r", "1", settings.NAS_MGMT, oid],
                       capture_output=True, text=True, timeout=10)
    return [l.strip().strip('"') for l in r.stdout.splitlines() if l.strip()] if r.returncode == 0 else None

def leases():
    """{ip: user} from the NAS (snmpd extend "leases"), or None if the NAS doesn't answer."""
    out = snmp("snmpwalk", ext_oid("4.1.2", "leases"))
    return None if out is None else dict(l.split(" ", 1) for l in out if " " in l)

def nagios():
    try:
        text = open(settings.NAGIOS_STATUS).read()
    except OSError:
        return None
    svc = []
    for block in re.findall(r"servicestatus \{(.*?)\}", text, re.S):
        f = dict(re.findall(r"^\s*(\w+)=(.*)$", block, re.M))
        svc.append({"host": f.get("host_name"), "service": f.get("service_description"),
                    "state": ["OK", "WARNING", "CRITICAL", "UNKNOWN"][int(f.get("current_state", 3))],
                    "output": f.get("plugin_output", "")})
    return svc

def month_arg(request):
    m = request.GET.get("month") or date.today().strftime("%Y-%m")
    if not re.fullmatch(r"\d{4}-\d{2}", m):
        raise Http404("month: YYYY-MM")
    return m

@login_required
def portal(request):
    svc = nagios()
    lines = snmp("snmpget", ext_oid("3.1.1", "lines"))
    return render(request, "noc/portal.html", {
        "svc": svc, "bad": [s for s in svc or [] if s["state"] != "OK"],
        "lines": lines[0] if lines else "?", "online": rows("SELECT count(*) AS n FROM radacct WHERE acctstoptime IS NULL")[0]["n"]})

@login_required
def wallboard(request):
    """Phase 11.12: big-screen status for the NOC wall; refreshes itself every 30 s."""
    svc = nagios()
    lines = snmp("snmpget", ext_oid("3.1.1", "lines"))
    today = rows("""SELECT (SELECT count(*) FROM radacct WHERE acctstarttime::date = current_date) AS calls,
                           (SELECT count(*) FROM radacct WHERE acctstoptime IS NULL) AS online,
                           (SELECT count(*) FROM noc_customer WHERE created::date = current_date) AS signups,
                           (SELECT coalesce(sum(acctinputoctets + acctoutputoctets), 0) FROM radacct
                             WHERE acctstarttime::date = current_date) AS octets""")[0]
    n = int(lines[0]) if lines and lines[0].isdigit() else None
    return render(request, "noc/wallboard.html", {
        "svc": svc or [], "bad": [s for s in svc or [] if s["state"] != "OK"], "nagios_ok": svc is not None,
        "lines": n, "line_slots": [i < (n or 0) for i in range(4)], "today": today,
        "mb": round(float(today["octets"]) / 1e6, 1), "now": datetime.now().strftime("%H:%M:%S")})

@login_required
def online(request):
    acct = rows("""SELECT username, host(framedipaddress) AS ip, acctstarttime, now() - acctstarttime AS online,
                          acctinputoctets, acctoutputoctets, nasportid FROM radacct WHERE acctstoptime IS NULL ORDER BY 2""")
    live = leases()
    for a in acct:
        a["lease"] = None if live is None else live.get(a["ip"])
        a["agree"] = live is not None and a["lease"] == a["username"]
    seen = {a["ip"] for a in acct}
    orphans = [] if live is None else [{"ip": ip, "user": u} for ip, u in sorted(live.items()) if ip not in seen]
    return render(request, "noc/online.html", {"acct": acct, "orphans": orphans, "nas_ok": live is not None,
                                               "flash": request.session.pop("flash", None)})

@login_required
@require_POST
def kick(request, user):
    if not re.fullmatch(r"[a-z0-9._-]{1,32}", user):
        raise Http404
    r = subprocess.run(settings.KICK_SSH + ["kick", user], capture_output=True, text=True, timeout=20)
    msg = (r.stdout or r.stderr).strip()[:200]
    acc = Account.objects.filter(username=user).first()
    if acc:  # Django's admin log (audit): who kicked whom
        LogEntry.objects.create(user=request.user, content_type=ContentType.objects.get_for_model(Account),
                                object_id=str(acc.pk), object_repr=str(acc), action_flag=CHANGE,
                                change_message=f"kicked: {msg}")
    request.session["flash"] = f"{user}: {msg}"
    return redirect("online")

def usage(month, user=None):
    return rows("""SELECT r.username, coalesce(g.groupname, '-') AS plan, count(*) AS calls,
                          coalesce(sum(r.acctsessiontime), 0)::bigint AS seconds,
                          coalesce(sum(r.acctinputoctets), 0)::bigint AS octets_in,
                          coalesce(sum(r.acctoutputoctets), 0)::bigint AS octets_out
                   FROM radacct r LEFT JOIN radusergroup g ON g.username = r.username
                   WHERE date_trunc('month', r.acctstarttime) = %s::date AND (%s::text IS NULL OR r.username = %s)
                   GROUP BY r.username, g.groupname ORDER BY 1""", [f"{month}-01", user, user])

def priced(u):
    total, extra = billing.charge(u["plan"], u["seconds"])
    # Decimal half-up, like the invoice arithmetic and PostgreSQL's round(): float round() shows 0.615 h as 0.61
    hours = (Decimal(u["seconds"]) / 3600).quantize(Decimal("0.01"), ROUND_HALF_UP)
    return {**u, "hours": hours, "extra": extra, "total": total}

@login_required
def billing_page(request):
    m = month_arg(request)
    return render(request, "noc/billing.html", {"month": m, "rows": [priced(u) for u in usage(m)]})

@login_required
def invoice(request, user, month):
    if not re.fullmatch(r"\d{4}-\d{2}", month):
        raise Http404
    u = usage(month, user)
    if not u:
        raise Http404("no usage")
    calls = rows("""SELECT acctstarttime, acctstoptime, acctsessiontime, host(framedipaddress) AS ip, acctterminatecause
                    FROM radacct WHERE username = %s AND date_trunc('month', acctstarttime) = %s::date ORDER BY 1""",
                 [user, f"{month}-01"])
    acc = Account.objects.filter(username=user).select_related("customer").first()
    return render(request, "noc/invoice.html", {"u": priced(u[0]), "month": month, "calls": calls, "acc": acc,
                                                "prices": billing.PRICES})

@login_required
def logs(request):
    q, day = request.GET.get("q", "").strip(), request.GET.get("day", "").strip()
    hits = deque(maxlen=500)
    if q or day:
        try:
            with open(settings.SYSLOG_FILE, errors="replace") as f:
                for line in f:
                    if (not q or q in line) and (not day or line.startswith(day)):
                        hits.append(line.rstrip())
        except OSError:
            pass
    return render(request, "noc/logs.html", {"q": q, "day": day, "hits": list(hits)})

@login_required
def flows(request):
    """Top subscribers by bytes received (downloads) and sent, over the last N minutes of NetFlow from the NAS."""
    mins = int(request.GET.get("minutes", "60")) if request.GET.get("minutes", "60").isdigit() else 60
    t = lambda d: d.strftime("%Y/%m/%d.%H:%M:%S")
    end = datetime.now(timezone.utc).replace(tzinfo=None); window = f"{t(end - timedelta(minutes=mins))}-{t(end)}"
    out = {}
    for key, stat, flt in (("down", "dstip/bytes", "dst net 10.64.1.0/24"), ("up", "srcip/bytes", "src net 10.64.1.0/24")):
        r = subprocess.run(["nfdump", "-R", settings.NFDUMP_DIR, "-t", window, "-s", stat, "-n", "10", "-q", flt],
                           capture_output=True, text=True, timeout=30)
        out[key] = r.stdout or r.stderr
    return render(request, "noc/flows.html", {"out": out, "minutes": mins})

def auth_check(request):
    """nginx auth_request for Nagios, MRTG, SmokePing and gitweb: one staff login for everything."""
    if not request.user.is_authenticated:
        return HttpResponse(status=401)
    resp = HttpResponse(status=204)
    resp["X-User"] = request.user.get_username()
    return resp

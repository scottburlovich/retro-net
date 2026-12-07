#!/usr/bin/env python3
"""Phase 10 NOC web client and page check. Logs in at http://127.0.0.1:8098 as a staff user from local/secrets/noc.env
(passwords never printed).
  t10_web.py pages [USER]                 every NOC page answers 200 after login, 302 to login before
  t10_web.py add-customer NAME PHONE USER PLAN  (password on stdin) customer + account through the admin forms
  t10_web.py set-active USER 0|1          tick/untick Active on the account
  t10_web.py kick USER                    the Kick button on Who's online
  t10_web.py get PATH                     print a page (after login)
Library: import t10_web; c = t10_web.Noc(); c.get("/online/")"""
import http.cookiejar, os, re, sys, urllib.error, urllib.parse, urllib.request

BASE = "http://127.0.0.1:8098"
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def staff():
    env = dict(l.strip().split("=", 1) for l in open(f"{REPO}/local/secrets/noc.env") if "=" in l)
    return dict(p.split(":", 1) for p in env["NOC_STAFF"].strip('"').split())

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a):
        return None

class Noc:
    def __init__(self, user="ops"):
        self.jar = http.cookiejar.CookieJar()
        self.op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar), NoRedirect)
        page = self.get("/accounts/login/")[1]
        self.post("/accounts/login/", {"username": user, "password": staff()[user], "next": "/"}, page)

    def req(self, path, data=None):
        try:
            r = self.op.open(urllib.request.Request(BASE + path, data=data, headers={"Referer": BASE + "/"}), timeout=60)
            return r.status, r.read().decode(errors="replace"), r.headers
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode(errors="replace"), e.headers

    def get(self, path):
        return self.req(path)

    def csrf(self, page):
        return re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', page).group(1)

    def post(self, path, fields, page=None):
        page = page if page is not None else self.get(path)[1]
        return self.req(path, urllib.parse.urlencode({"csrfmiddlewaretoken": self.csrf(page), **fields}).encode())

    def form(self, path, changes):
        """Submit an admin change/add form with its current values plus changes (checkboxes: True/False)."""
        page = self.get(path)[1]
        f = {}
        for m in re.finditer(r"<input[^>]*>", page):
            tag = m.group(0); n = re.search(r'name="([^"]+)"', tag); t = re.search(r'type="([^"]+)"', tag)
            if not n or (t and t.group(1) in ("submit", "password")):
                continue
            if t and t.group(1) == "checkbox":
                if "checked" in tag: f[n.group(1)] = "on"
                continue
            v = re.search(r'value="([^"]*)"', tag); f[n.group(1)] = v.group(1) if v else ""
        for m in re.finditer(r'<select name="([^"]+)"[^>]*>(.*?)</select>', page, re.S):
            sel = re.search(r'<option value="([^"]*)" selected', m.group(2)); f[m.group(1)] = sel.group(1) if sel else ""
        for k, v in changes.items():
            if v is True: f[k] = "on"
            elif v is False: f.pop(k, None)
            else: f[k] = v
        f.pop("csrfmiddlewaretoken", None)
        return self.post(path, f, page)

    def account_id(self, user):
        page = self.get(f"/admin/noc/account/?q={user}")[1]
        m = re.search(r'href="/admin/noc/account/(\d+)/change/[^"]*">' + re.escape(user) + "<", page)
        return m and m.group(1)

PAGES = ["/", "/online/", "/billing/", "/logs/?q=pppd", "/flows/", "/admin/", "/admin/noc/customer/", "/admin/noc/account/",
         "/admin/noc/ticket/", "/nagios4/cgi-bin/tac.cgi", "/nagios4/cgi-bin/status.cgi?host=all", "/mrtg/",
         "/smokeping/smokeping.cgi", "/gitweb/"]

def main():
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    if a[0] == "pages":
        anon = Noc.__new__(Noc); anon.jar = http.cookiejar.CookieJar()
        anon.op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(anon.jar), NoRedirect)
        c, bad = Noc(a[1] if len(a) > 1 else "ops"), 0
        for p in PAGES:
            s0 = anon.get(p)[0]; s, body, _ = c.get(p)
            ok = s == 200 and s0 == 302
            bad += not ok
            print(f"{'ok ' if ok else 'BAD'} anon={s0} staff={s} {len(body):6d}B {p}")
        sys.exit(1 if bad else 0)
    c = Noc()
    if a[0] == "add-customer":
        name, phone, user, plan = a[1:5]; pw = sys.stdin.readline().strip()
        s, body, h = c.form("/admin/noc/customer/add/", {"name": name, "address": "1 Lab Lane, Lab City", "phone": phone,
                                                          "status": "active", "_continue": "Save and continue"})
        cid = re.search(r"/customer/(\d+)/", h.get("Location", ""))
        if s != 302 or not cid:
            sys.exit(f"customer: HTTP {s} " + " ".join(re.findall(r'class="errorlist[^"]*"><li>([^<]+)', body)))
        s, body, h = c.form("/admin/noc/account/add/", {"customer": cid.group(1), "username": user, "plan": plan,
                                                         "password": pw, "mailbox": True, "webspace": True, "active": True,
                                                         "_save": "Save"})
        print("account:", s, h.get("Location", "") or " ".join(re.findall(r'class="errorlist[^"]*"><li>([^<]+)', body)))
        sys.exit(0 if s == 302 else 1)
    if a[0] == "set-active":
        i = c.account_id(a[1])
        s, _, _ = c.form(f"/admin/noc/account/{i}/change/", {"active": a[2] == "1", "_save": "Save"})
        print("set-active:", s); sys.exit(0 if s == 302 else 1)
    if a[0] == "kick":
        page = c.get("/online/")[1]
        s, _, h = c.post(f"/kick/{a[1]}/", {}, page)
        flash = re.search(r'class="flash">([^<]*)', c.get("/online/")[1])  # shown once, then gone
        print("kick:", s, flash.group(1) if flash else "no message")
        sys.exit(0 if s == 302 else 1)
    if a[0] == "get":
        s, body, _ = c.get(a[1]); print(s); print(body)

if __name__ == "__main__":
    main()

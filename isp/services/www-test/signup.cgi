#!/usr/bin/python3 -I
"""/srv/www-test/cgi-bin/signup (Phase 11.2): the signup form's POST target, run by busybox httpd as www-data.
Validates the form (trust boundary: anyone on a call reaches it), writes one request to /var/spool/retro-signup and
waits up to 20 s for retro-signup (root, systemd path unit) to answer in <id>.done. It never touches the database.
Self-test: signup.cgi --self-test"""
import json, os, re, secrets, sys, time, urllib.parse

SPOOL = os.environ.get("RETRO_SIGNUP_SPOOL", "/var/spool/retro-signup")
RULES = {  # no quotes or backslashes anywhere: the values end up in SQL (retro-signup also escapes)
    "name": r"[A-Za-z][A-Za-z .,-]{1,59}", "address": r"[A-Za-z0-9][A-Za-z0-9 .,#-]{3,99}",
    "phone": r"\d{3}-555-01\d\d", "username": r"[a-z][a-z0-9]{2,15}", "password": r"[A-Za-z0-9]{6,16}",
    "plan": r"hobbyist|unlimited"}

def validate(form):
    bad = [k for k, rx in RULES.items() if not re.fullmatch(rx, form.get(k, ""))]
    return {k: form[k] for k in RULES}, bad

def page(title, body, status="200 OK"):
    sys.stdout.write(f"Status: {status}\r\nContent-Type: text/html\r\n\r\n<HTML><HEAD><TITLE>{title}</TITLE></HEAD>"
                     f"<BODY BGCOLOR=\"#FFFFFF\"><H1>{title}</H1>{body}<HR><P><A HREF=\"/signup.html\">Back to the form</A></P>"
                     "</BODY></HTML>\n")

def main():
    if os.environ.get("REQUEST_METHOD") != "POST":
        return page("Method not allowed", "<P>Use the signup form.</P>", "405 Method Not Allowed")
    n = min(int(os.environ.get("CONTENT_LENGTH") or 0), 2048)
    form = {k: v[0] for k, v in urllib.parse.parse_qs(sys.stdin.read(n)).items()}
    req, bad = validate(form)
    if bad:
        return page("Please check the form", "<P>These fields need fixing: " + ", ".join(bad) + ".</P>", "400 Bad Request")
    rid = secrets.token_hex(8)
    tmp = f"{SPOOL}/{rid}.tmp"
    with open(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
        json.dump(req, f)
    os.rename(tmp, f"{SPOOL}/{rid}.req")  # the path unit fires on *.req
    for _ in range(40):
        time.sleep(0.5)
        try:
            res = json.load(open(f"{SPOOL}/{rid}.done"))
            break
        except (OSError, ValueError):
            continue
    else:
        return page("Signup is busy", "<P>Please try again in a few minutes.</P>", "503 Service Unavailable")
    if res.get("ok"):
        page("Welcome to RetroNet!", f"<P>Your account <B>{req['username']}</B> is ready ({req['plan']} plan).</P>"
             f"<P>Hang up, then dial <B>555-0142</B> with your new user name and password.<BR>"
             f"E-mail: {req['username']}@retronet.test &middot; Home page: http://www.retronet.test/~{req['username']}/</P>")
    else:
        page("Sorry", f"<P>{res.get('error', 'signup failed')}</P>", "409 Conflict")

def self_test():
    ok = {"name": "Pat Doe", "address": "12 Elm St.", "phone": "312-555-0177", "username": "pat77", "password": "abc123",
          "plan": "hobbyist"}
    assert validate(ok)[1] == []
    for k, v in [("name", "x'; DROP TABLE radcheck; --"), ("username", "Root"), ("password", "a b"), ("plan", "lab"),
                 ("phone", "312-555-1234"), ("address", "1 \\ St")]:
        assert validate({**ok, k: v})[1] == [k], (k, v)
    print("signup.cgi self-test passed")

if __name__ == "__main__":
    self_test() if sys.argv[1:] == ["--self-test"] else main()

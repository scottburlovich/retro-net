#!/usr/bin/env python3
"""T6: exercise the ISP1 services from the NAS (runs in the VM). Passwords arrive on stdin as user:password lines.

Usage (repo root): ssh -F local/ssh_config retrolab 'python3 -I - ' < tests/t6_services.py   -- not used; see run below
    { cat tests/t6_services.py; echo '#--users--'; cat local/secrets/services-users; } | ssh -F local/ssh_config retrolab 'python3 -I -c "import sys; s=sys.stdin.read(); code,u=s.split(\"#--users--\\n\"); exec(code, {\"__name__\": \"__main__\", \"USERS\": u})"'
"""
import ftplib, io, poplib, smtplib, socket, time, urllib.request

def users():
    return dict(l.split(":", 1) for l in USERS.split() if ":" in l)  # noqa: F821 (injected)

def check(name, fn):
    try:
        print(f"{name}: PASS {fn() or ''}")
    except Exception as e:  # report and keep going
        print(f"{name}: FAIL {type(e).__name__}: {e}")

def http(path):
    with urllib.request.urlopen("http://10.65.0.80" + path, timeout=10) as r:
        return r.status, r.read()

def t01():
    out = []
    for p in ("/", "/search.html", "/help.html", "/~dialtest/"):
        st, body = http(p); assert st == 200, (p, st); out.append(f"{p}={len(body)}B")
    return " ".join(out)

def t02():
    pw = users()["dialtest"]
    page = b"<HTML><BODY><H1>T6-02 upload " + time.strftime("%H:%M:%S").encode() + b"</H1></BODY></HTML>\n"
    with ftplib.FTP("10.65.0.80", timeout=15) as f:
        f.login("dialtest", pw); f.cwd("public_html"); f.storbinary("STOR t6.html", io.BytesIO(page))
    st, body = http("/~dialtest/t6.html"); assert body == page, body[:80]
    return "uploaded via FTP (passive) and served by nginx"

def t03():
    u = users(); stamp = f"T6-03 {time.time():.0f}"
    with smtplib.SMTP("10.65.0.25", 25, timeout=15) as s:
        s.sendmail("dialtest@retronet.test", ["retrouser@retronet.test"],
                   f"From: dialtest@retronet.test\r\nTo: retrouser@retronet.test\r\nSubject: {stamp}\r\n\r\nhello\r\n")
    time.sleep(2)
    p = poplib.POP3("10.65.0.25", 110, timeout=15); p.user("retrouser"); p.pass_(u["retrouser"])
    n = len(p.list()[1]); msgs = [b"\n".join(p.retr(i)[1]) for i in range(1, n + 1)]; p.quit()
    assert any(stamp.encode() in m for m in msgs), f"{n} msgs, stamp missing"
    return f"delivered and fetched by POP3 ({n} msgs in box)"

def t04():
    with smtplib.SMTP("10.65.0.25", 25, timeout=15) as s:
        s.ehlo(); s.mail("dialtest@retronet.test"); code, msg = s.rcpt("someone@example.com")
    assert code >= 500, (code, msg)
    return f"RCPT someone@example.com -> {code} {msg.decode()[:60]}"

def raw(host, port, lines, wait=1.5):
    s = socket.create_connection((host, port), timeout=10); out = b""
    for l in lines:
        s.sendall(l.encode() + b"\r\n"); time.sleep(wait)
        s.settimeout(0.5)
        try:
            while chunk := s.recv(65536): out += chunk
        except socket.timeout:
            pass
    s.close(); return out.decode(errors="replace")

def t05():
    subj = f"T6-05 {time.time():.0f}"
    out = raw("10.65.0.119", 119, ["MODE READER", "LIST ACTIVE retronet.*", "POST",
              f"From: dialtest@retronet.test\r\nNewsgroups: retronet.test\r\nSubject: {subj}\r\n\r\ntest post\r\n.",
              "GROUP retronet.test", "QUIT"], wait=2)
    assert "retronet.general" in out and "240" in out, out[-300:]
    out2 = raw("10.65.0.119", 119, ["GROUP retronet.test", "XOVER 1-", "QUIT"], wait=2)
    assert subj in out2, out2[-300:]
    return "groups listed, article posted (240) and read back"

def t06():
    a = socket.create_connection(("10.65.0.66", 6667), timeout=10)
    b = socket.create_connection(("10.65.0.66", 6667), timeout=10)
    for s, n in ((a, "t6a"), (b, "t6b")):
        s.sendall(f"NICK {n}\r\nUSER {n} 0 * :{n}\r\nJOIN #retronet\r\n".encode())
    time.sleep(2); a.sendall(b"PRIVMSG #retronet :hello from t6a\r\n"); time.sleep(2)
    b.settimeout(1); got = b""
    try:
        while chunk := b.recv(65536): got += chunk
    except socket.timeout:
        pass
    for s in (a, b): s.sendall(b"QUIT\r\n"); s.close()
    assert b"hello from t6a" in got, got[-300:]
    return "message relayed in #retronet between two clients"

if __name__ == "__main__":
    for name, fn in (("T6-01 http", t01), ("T6-02 ftp", t02), ("T6-03 mail", t03), ("T6-04 norelay", t04),
                     ("T6-05 news", t05), ("T6-06 irc", t06)):
        check(name, fn)

#!/usr/bin/env python3
"""Period web cache (Phase 11.10, D25): a one-time harvest from the Wayback Machine on the host, replayed offline by
ISP1's CACHE node (nginx proxy at cache.retronet.test:8080). The lab itself never fetches anything.
Usage: archive.py [--dry-run] harvest [SITE_URL ...]   (default: isp/archive/sites.txt)
         Nearest capture to TARGET for each site's front page, its images/CSS/frames and a few same-site pages;
         captures outside 1998-2000 are skipped. One request per DELAY s, backs off on 429/503; writes
         ~/RetroLab/archive/warc/<host>.warc.gz (stdlib WARC/1.0, one gzip member per record).
       archive.py [--dry-run] tree
         WARCs -> ~/RetroLab/build/archive-tree/<host>/<path> plus the cache's own index page, for build-isp1.py.
       archive.py --self-test
Internet Archive terms (archive.org/about/terms, 2014-12-31): scholarship/research use, fair use, no interference
with their servers, no collecting personal data -> corporate/news/organisation sites only, no personal homepages,
private use, WARCs never in git."""
import gzip, html.parser, io, os, re, sys, time, urllib.error, urllib.parse, urllib.request, uuid

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
LAB = os.path.expanduser("~/RetroLab")
WARCS = f"{LAB}/archive/warc"
TREE = f"{LAB}/build/archive-tree"
TARGET, FIRST, LAST = "19990615120000", "1998", "2000"
DELAY = 6.0                    # s between requests: ~10/min, well under the ~24/min clients report as Wayback's limit
PAGES, PER_SITE = 8, 35        # same-site pages followed from the front page; resources per site
UA = "retro-net-lab/1.0 (private offline hobby archive; about 10 requests per minute)"
SAFE = re.compile(r"^/[A-Za-z0-9._~/-]*$")   # paths we can store as files and serve unchanged (no query strings)

def store_path(url):
    """URL -> path under the tree, or None if not storable. Extension-less paths become directories (nginx
    try_files $uri $uri/index.html), so /foo and /foo/bar.gif can both exist."""
    u = urllib.parse.urlsplit(url)
    if u.scheme != "http" or u.query or not u.hostname or not SAFE.match(u.path or "/") or ".." in u.path:
        return None
    p = u.path or "/"
    if p.endswith("/"):
        p += "index.html"
    elif "." not in p.rsplit("/", 1)[1]:
        p += "/index.html"
    return f"{u.hostname.lower()}{p}"

class Refs(html.parser.HTMLParser):
    """Page requisites (img/background/css/frames/scripts) and same-page links."""
    def __init__(self):
        super().__init__(convert_charrefs=True); self.req, self.links = [], []
    def handle_starttag(self, tag, attrs):
        a = {k: v for k, v in attrs if v}
        for k in ("src", "background", "lowsrc"):
            if k in a and tag in ("img", "body", "table", "td", "frame", "iframe", "script", "input", "embed", "layer"):
                self.req.append(a[k])
        if tag == "link" and "stylesheet" in a.get("rel", "").lower() and "href" in a:
            self.req.append(a["href"])
        if tag in ("a", "area") and "href" in a:
            self.links.append(a["href"])

def refs(base, body):
    p = Refs()
    try:
        p.feed(body.decode("latin1"))
    except Exception:
        pass
    clean = lambda xs: [urllib.parse.urldefrag(urllib.parse.urljoin(base, x.strip()))[0] for x in xs]
    return clean(p.req), clean(p.links)

class Wayback:
    def __init__(self, dry):
        self.dry, self.last, self.count = dry, 0.0, 0
    def get(self, url):
        """Nearest capture to TARGET via the id_ (unmodified content) replay. Returns (original url, 14-digit
        timestamp, content type, body) or None."""
        for attempt in range(4):
            time.sleep(max(0.0, self.last + DELAY - time.time()))
            self.last = time.time(); self.count += 1
            req = urllib.request.Request(f"https://web.archive.org/web/{TARGET}id_/{url}", headers={"User-Agent": UA})
            try:
                with urllib.request.urlopen(req, timeout=60) as r:
                    m = re.match(r"https?://web\.archive\.org/web/(\d{14})id_/(.*)$", r.geturl())
                    if not m:
                        return None
                    return m.group(2), m.group(1), r.headers.get("Content-Type", "application/octet-stream"), r.read()
            except urllib.error.HTTPError as e:
                if e.code in (429, 503):
                    wait = int(e.headers.get("Retry-After") or 60) * (attempt + 1)
                    print(f"  {e.code}: backing off {wait}s"); time.sleep(wait); continue
                return None
            except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
                print(f"  {url}: {e}"); time.sleep(30)
        sys.exit("Wayback keeps refusing (429/503): stopping the harvest to stay polite")

def warc_record(f, rtype, uri, date, block, ctype):
    head = (f"WARC/1.0\r\nWARC-Type: {rtype}\r\nWARC-Record-ID: <urn:uuid:{uuid.uuid4()}>\r\nWARC-Date: {date}\r\n"
            + (f"WARC-Target-URI: {uri}\r\n" if uri else "") + f"Content-Type: {ctype}\r\nContent-Length: {len(block)}\r\n\r\n")
    with gzip.GzipFile(fileobj=f, mode="wb") as g:
        g.write(head.encode() + block + b"\r\n\r\n")

def warc_date(ts):
    return f"{ts[0:4]}-{ts[4:6]}-{ts[6:8]}T{ts[8:10]}:{ts[10:12]}:{ts[12:14]}Z"

def response(f, url, ts, ctype, body):
    http = f"HTTP/1.0 200 OK\r\nContent-Type: {ctype}\r\nContent-Length: {len(body)}\r\n\r\n".encode() + body
    warc_record(f, "response", url, warc_date(ts), http, "application/http; msgtype=response")

def read_warc(path):
    """Yield (uri, warc date, content type, body) for response records."""
    data = gzip.open(path).read(); i = 0
    while i < len(data):
        end = data.index(b"\r\n\r\n", i)
        head = dict(l.split(": ", 1) for l in data[i:end].decode().split("\r\n")[1:])
        n = int(head["Content-Length"]); block = data[end + 4:end + 4 + n]; i = end + 4 + n + 4
        if head["WARC-Type"] == "response":
            h, body = block.split(b"\r\n\r\n", 1)
            ct = next((l.split(": ", 1)[1] for l in h.decode("latin1").split("\r\n") if l.lower().startswith("content-type:")), "")
            yield head["WARC-Target-URI"], head["WARC-Date"], ct, body

def harvest(sites, dry):
    print(f"harvest {len(sites)} sites near {TARGET} ({FIRST}-{LAST}), {PER_SITE} resources/site max, "
          f"{DELAY}s apart -> {WARCS}")
    if dry:
        for s in sites:
            print(" ", s)
        return
    os.makedirs(WARCS, exist_ok=True)
    wb = Wayback(dry)
    for site in sites:
        host = urllib.parse.urlsplit(site).hostname
        out = f"{WARCS}/{host}.warc.gz"
        if os.path.exists(out):
            print(f"{host}: {out} exists, skipped"); continue
        part = out + ".part"
        with open(part, "wb") as f:
            warc_record(f, "warcinfo", None, time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                        f"software: retro-net tools/archive.py\r\nformat: WARC/1.0\r\nsource: Wayback Machine id_ "
                        f"replay nearest {TARGET}\r\n".encode(), "application/warc-fields")
            queue, seen, pages, kept = [(site, True)], set(), 0, 0
            while queue and len(seen) < PER_SITE:
                url, is_page = queue.pop(0)
                if url in seen or not store_path(url):
                    continue
                seen.add(url)
                got = wb.get(url)
                if not got:
                    print(f"  miss {url}"); continue
                orig, ts, ctype, body = got
                if not FIRST <= ts[:4] <= LAST:
                    print(f"  skip {url}: nearest capture {ts[:8]}"); continue
                for u in {url, orig}:          # a captured redirect (yahoo.com -> www.yahoo.com) is stored under both
                    if store_path(u):
                        response(f, u, ts, ctype, body)
                kept += 1; print(f"  {ts[:8]} {len(body):>7} {orig}")
                if ctype.startswith("text/html"):
                    req, links = refs(orig, body)
                    queue = [(u, False) for u in req] + queue      # requisites first, so pages render whole
                    if is_page and pages < PAGES:
                        for u in links:
                            if urllib.parse.urlsplit(u).hostname == urllib.parse.urlsplit(orig).hostname and pages < PAGES:
                                queue.append((u, False)); pages += 1
        os.rename(part, out)
        print(f"{host}: {kept} captures, {wb.count} requests so far")

INDEX = """<HTML><HEAD><TITLE>RetroNet Web Cache</TITLE></HEAD>
<BODY BGCOLOR="#FFFFFF"><H1>RetroNet Web Cache</H1>
<P>Point your browser's HTTP proxy at <B>cache.retronet.test</B> port <B>8080</B> to browse these sites as they were.
RetroNet's own sites (retronet.test, bluewave.test) still come straight through.</P>
<UL>
{items}
</UL>
<P><I>Pages come from the Internet Archive's Wayback Machine (archive.org), harvested once for this private lab.
Not every page or picture was archived.</I></P></BODY></HTML>
"""
NOT_FOUND = """<HTML><HEAD><TITLE>Not in cache</TITLE></HEAD><BODY BGCOLOR="#FFFFFF">
<H2>Not in the RetroNet Web Cache</H2><P>This page was not archived. Try the
<A HREF="http://cache.retronet.test/">list of cached sites</A>.</P></BODY></HTML>
"""

def tree(dry):
    print(f"tree {WARCS} -> {TREE}")
    if dry:
        return
    if os.path.exists(TREE):
        sys.exit(f"refusing: {TREE} exists (move it aside first)")
    sites = []
    for w in sorted(os.listdir(WARCS)):
        if not w.endswith(".warc.gz"):
            continue
        first = None
        for uri, date, _ct, body in read_warc(f"{WARCS}/{w}"):
            p = store_path(uri)
            if not p:
                continue
            os.makedirs(os.path.dirname(f"{TREE}/{p}"), exist_ok=True)
            open(f"{TREE}/{p}", "wb").write(body)
            first = first or (uri, date)
        if first:
            home = f"http://{w[:-len('.warc.gz')]}/"      # the site as listed, not the host the capture redirected to
            sites.append(f'<LI><A HREF="{home}">{home}</A> ({first[1][:10]})')
    os.makedirs(f"{TREE}/cache.retronet.test", exist_ok=True)
    open(f"{TREE}/cache.retronet.test/index.html", "w").write(INDEX.format(items="\n".join(sites)))
    open(f"{TREE}/cache.retronet.test/notcached.html", "w").write(NOT_FOUND)
    n = sum(len(fs) for _, _, fs in os.walk(TREE))
    print(f"{len(sites)} sites, {n} files")

def self_test():
    assert store_path("http://www.yahoo.com/") == "www.yahoo.com/index.html"
    assert store_path("http://WWW.CNN.com/images/x.gif") == "www.cnn.com/images/x.gif"
    assert store_path("http://slashdot.org/about") == "slashdot.org/about/index.html"
    assert store_path("http://a.com/cgi-bin/x?y=1") is None and store_path("https://a.com/") is None
    assert store_path("http://a.com/a b.gif") is None and store_path("http://a.com/../etc/passwd") is None
    req, links = refs("http://a.com/d/", b'<BODY BACKGROUND="bg.gif"><IMG SRC="/i.gif"><A HREF="p.html#x">p</A>')
    assert req == ["http://a.com/d/bg.gif", "http://a.com/i.gif"] and links == ["http://a.com/d/p.html"], (req, links)
    f = io.BytesIO(); response(f, "http://a.com/", "19990615120000", "text/html", b"<P>hi")
    path = os.path.join(os.environ.get("TMPDIR", "/tmp"), f"archive-selftest-{os.getpid()}.warc.gz")
    open(path, "wb").write(f.getvalue())
    assert list(read_warc(path)) == [("http://a.com/", "1999-06-15T12:00:00Z", "text/html", b"<P>hi")]
    os.remove(path)
    print("archive self-test passed")

def main():
    dry = "--dry-run" in sys.argv
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if "--self-test" in sys.argv:
        return self_test()
    if args[:1] == ["harvest"]:
        sites = args[1:] or [l.split("#")[0].strip() for l in open(f"{REPO}/isp/archive/sites.txt")
                              if l.split("#")[0].strip()]
        return harvest(sites, dry)
    if args == ["tree"]:
        return tree(dry)
    sys.exit(__doc__)

if __name__ == "__main__":
    main()

"""Pages that need JavaScript (no RSS, no server-side HTML): render with headless Google Chrome, then read the DOM.

First user: ssc.gov.vn (State Securities Commission portal, Oracle ADF). Plain download returns only a 6 KB loader.
Chrome is used from the Mac's own install; if it is missing the source fails with a clear message (doctor shows it).
"""
import re
import shutil
import subprocess
import tempfile
from datetime import datetime, timedelta, timezone
from html import unescape

from .net import FetchError

CHROME_PATHS = ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                "/Applications/Chromium.app/Contents/MacOS/Chromium"]


def chrome_path():
    for p in CHROME_PATHS:
        if shutil.which(p):
            return p
    return shutil.which("google-chrome") or shutil.which("chromium")


def render(url, budget_ms=15000, timeout=120):
    """Return the page's DOM after scripts ran. Raises FetchError."""
    exe = chrome_path()
    if not exe:
        raise FetchError("Google Chrome not found (needed for JavaScript pages)")
    with tempfile.TemporaryDirectory() as prof:  # own profile: never clashes with the Chrome you have open
        try:
            r = subprocess.run([exe, "--headless=new", "--no-sandbox", "--disable-gpu", f"--user-data-dir={prof}",
                                f"--virtual-time-budget={budget_ms}", "--dump-dom", url],
                               capture_output=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            raise FetchError(f"Chrome timed out after {timeout}s")
    dom = r.stdout.decode("utf-8", "replace")
    if len(dom) < 5000:
        raise FetchError(f"Chrome returned only {len(dom)} bytes")
    return dom


_A = re.compile(r'<a\b[^>]*?href="([^"]+)"[^>]*>(.*?)</a>(.{0,300}?)(?=<a\b|$)', re.S)
_DATE = re.compile(r'class="time"[^>]*>\s*(\d{1,2})/(\d{1,2})/(\d{4})')


def parse_portal_dom(dom, base, link_re, tz, date_re=None, strip_query=False):
    """Articles from a portal home page: an <a> with a title whose href matches link_re, and a
    <span class="time">dd/mm/yyyy</span> right after it. Same article seen twice keeps the first title and any date.
    date_re (optional, per source) replaces the date pattern; it must capture day, month, year
    (vifc.gov.vn: "Ngày đăng: 26/11/2026" inside the link card; itpc: "(25/11/2026)" after the link).
    strip_query: drop everything after "?" in the link (itpc adds long redirect parameters)."""
    date_pat = re.compile(date_re) if date_re else _DATE
    found = {}
    for href, inner, after in _A.findall(dom):
        if not re.search(link_re, href):
            continue
        href = unescape(href)
        title = re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", inner))).strip()
        key = href.split("?")[0] if strip_query else href.split("&")[0]
        m = date_pat.search(inner) or date_pat.search(after)  # the date sits inside the link on the top stories
        cut = re.search(r"\s*\(\d{1,2}/\d{1,2}/\d{4}\)\s*(.*)$", title)  # "Title (23/11/2026) summary..." (itpc)
        if cut:
            title = title[:cut.start()]
            if cut.group(1) and not found.get(key, {}).get("summary"):
                found.setdefault(key, {"title": "", "published": None})["summary"] = cut.group(1)[:400]
        title = re.sub(r"\s*\d{1,2}/\d{1,2}/\d{4}\s*$", "", title)
        title = re.sub(r"^(?:Ngày đăng|Posted|Published)?:?\s*\d{1,2}/\d{1,2}/\d{4}\s*", "", title)
        item = found.setdefault(key, {"title": "", "published": None})
        if len(title) > len(item["title"]) and len(title) > 15:
            item["title"] = title
        if m and not item["published"]:
            d, mo, y = (int(x) for x in m.groups())
            item["published"] = datetime(y, mo, d, 12, tzinfo=tz).astimezone(timezone.utc).isoformat()
    out = []
    for href, it in found.items():
        if it["title"]:
            out.append({"title": it["title"][:200], "link": href if href.startswith("http") else base + href,
                        "published": it["published"], "summary": it.get("summary", "")})
    return out

"""Collectors. Each returns a source result dict and never raises: failures become coverage entries.

Result shape: {"id", "name", "kind", "tier", "status": ok|empty|failed, "error", "retrieved", ...data}
"""
import csv
import email.utils
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from html import unescape

from .net import FetchError, fetch, fetch_curl, save_snapshot
from . import browser

UTC = timezone.utc


def now_utc():
    return datetime.now(UTC)


def _result(src, kind, tier, **extra):
    r = {"id": src["id"], "name": src["name"], "kind": kind, "tier": tier,
         "status": "ok", "error": "", "retrieved": now_utc().isoformat(timespec="seconds")}
    r.update(extra)
    return r


# ---------- FRED (official US data, tier A) ----------

def parse_fred_csv(text, sid):
    rows = list(csv.reader(io.StringIO(text)))
    if not rows or rows[0][0] not in ("observation_date", "DATE"):
        raise ValueError("not a FRED CSV (got an error page?)")
    idx = rows[0].index(sid) if sid in rows[0] else 1
    pts = []
    for r in rows[1:]:
        if len(r) <= idx or r[idx].strip() in ("", "."):
            continue
        try:
            pts.append((r[0], float(r[idx])))
        except ValueError:
            continue
    return pts


def yoy(pts):
    """Year-on-year % change, matched by date (same month a year earlier), so a missing month
    in the source can never shift the comparison."""
    by_date = dict(pts)
    out = []
    for d, v in pts:
        prev = by_date.get(f"{int(d[:4]) - 1}{d[4:]}")
        if prev:
            out.append((d, round((v / prev - 1) * 100, 2)))
    return out


def parse_fred_api(text):
    return [(o["date"], float(o["value"])) for o in json.loads(text)["observations"] if o["value"] not in (".", "")]


# ---------- other official, keyless data providers ----------
# Tested 2026-10-19: FRED's keyless CSV link timed out repeatedly, so each number uses the
# publisher's own keyless source first and FRED only as a fallback.

def _mdy(s):
    return datetime.strptime(s.strip(), "%m/%d/%Y").date().isoformat()


def parse_treasury_csv(text, field):
    rows = list(csv.DictReader(io.StringIO(text)))
    if not rows or "Date" not in rows[0]:
        raise ValueError("not a Treasury yield CSV")
    pts = []
    for r in rows:
        try:
            if field == "10Y-2Y":
                v = float(r["10 Yr"]) - float(r["2 Yr"])
            else:
                v = float(r[field])
        except (KeyError, ValueError, TypeError):
            continue
        pts.append((_mdy(r["Date"]), round(v, 4)))
    return sorted(pts)


def parse_cboe_csv(text, field="CLOSE"):
    rows = list(csv.DictReader(io.StringIO(text)))
    if not rows or field not in rows[0]:
        raise ValueError("not a Cboe history CSV")
    return [(_mdy(r["DATE"]), float(r[field])) for r in rows if r.get(field)]


def parse_nyfed(text, field):
    rows = json.loads(text)["refRates"]
    return sorted((r["effectiveDate"], float(r[field])) for r in rows if r.get(field) is not None)


def parse_bls(text):
    data = json.loads(text)
    if data.get("status") != "REQUEST_SUCCEEDED":
        raise ValueError(f"BLS: {data.get('message')}")
    rows = data["Results"]["series"][0]["data"]
    out = []
    for r in rows:
        if not r["period"].startswith("M") or r["period"] == "M13":
            continue
        try:
            out.append((f"{r['year']}-{r['period'][1:]}-01", float(r["value"])))
        except ValueError:  # BLS marks a month it did not publish with '-'
            continue
    return sorted(out)


_EIA_ROW = re.compile(r"<td class='B6'>(?:&nbsp;)*\s*(\d{4}) (\w{3})-\s?(\d{1,2}) to [^<]*</td>((?:\s*<td class='B3'>[^<]*</td>){1,5})")
_EIA_CELL = re.compile(r"<td class='B3'>([^<]*)</td>")


def parse_eia_daily(html):
    pts = []
    for y, mon, d, cells in _EIA_ROW.findall(html):
        start = datetime.strptime(f"{y} {mon} {d}", "%Y %b %d").date()
        for i, v in enumerate(_EIA_CELL.findall(cells)):
            try:
                pts.append(((start + timedelta(days=i)).isoformat(), float(v)))
            except ValueError:
                continue
    if not pts:
        raise ValueError("no price rows found in the EIA page")
    return pts


def _provider_request(spec, days):
    """Return (url, page, publisher, parser, snapshot extension) for a series spec."""
    p = spec.get("provider", "fred")
    start = (now_utc() - timedelta(days=days)).date()
    if p == "treasury":
        y = now_utc().year
        url = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/"
               f"{y}/all?type=daily_treasury_yield_curve&field_tdr_date_value={y}&page&_format=csv")
        return (url, "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_yield_curve",
                "U.S. Department of the Treasury", lambda b: parse_treasury_csv(b.decode(), spec["field"]), "csv")
    if p == "cboe":
        return ("https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv",
                "https://www.cboe.com/tradable_products/vix/", "Cboe Global Markets",
                lambda b: parse_cboe_csv(b.decode()), "csv")
    if p == "nyfed":
        return ("https://markets.newyorkfed.org/api/rates/unsecured/effr/last/120.json",
                "https://www.newyorkfed.org/markets/reference-rates/effr", "Federal Reserve Bank of New York",
                lambda b: parse_nyfed(b.decode(), spec["field"]), "json")
    if p == "bls":
        return (f"https://api.bls.gov/publicAPI/v1/timeseries/data/{spec['bls_id']}",
                f"https://data.bls.gov/timeseries/{spec['bls_id']}", "U.S. Bureau of Labor Statistics",
                lambda b: parse_bls(b.decode()), "json")
    if p == "eia":
        return (spec["url"], spec["url"], "U.S. Energy Information Administration",
                lambda b: parse_eia_daily(b.decode("latin-1")), "html")
    fid = spec.get("fred_id", spec["id"])
    key = os.environ.get("FRED_API_KEY")
    if key:  # free key from fred.stlouisfed.org; more reliable than the keyless link
        url = (f"https://api.stlouisfed.org/fred/series/observations?series_id={fid}&file_type=json"
               f"&observation_start={start}&api_key={key}")
        return (url, f"https://fred.stlouisfed.org/series/{fid}", "FRED, Federal Reserve Bank of St. Louis",
                lambda b: parse_fred_api(b.decode()), "json")
    return (f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={fid}&cosd={start}",
            f"https://fred.stlouisfed.org/series/{fid}", "FRED, Federal Reserve Bank of St. Louis",
            lambda b: parse_fred_csv(b.decode("utf-8", "replace"), fid), "csv")


def fred_series(spec, snap_dir, days=430):
    """Fetch one numeric series from its provider (name kept: FRED was the first provider)."""
    url, page, publisher, parse, ext = _provider_request(spec, days)
    safe_url = re.sub(r"api_key=[^&]+", "api_key=HIDDEN", url)
    res = _result(spec, "series", "A", url=safe_url, page=page, publisher=publisher, points=[])
    try:
        body = fetch(url, timeout=spec.get("timeout", 45))
        res["snapshot"] = save_snapshot(snap_dir, f"series_{spec['id']}.{ext}", body)
        pts = parse(body)
        if spec.get("transform") == "yoy":
            pts = yoy(pts)
        cutoff = (now_utc() - timedelta(days=days)).date().isoformat()
        res["points"] = [p for p in pts if p[0] >= cutoff]
        if not res["points"]:
            res["status"] = "empty"
    except (FetchError, ValueError, KeyError) as e:
        res.update(status="failed", error=str(e).replace(os.environ.get("FRED_API_KEY") or "\0", "HIDDEN"))
    return res


# ---------- RSS / Atom feeds ----------

_TAG_RE = re.compile(r"<[^>]+>")


def clean_text(s, limit=300):
    s = _TAG_RE.sub(" ", unescape(s or ""))
    s = re.sub(r"\s+", " ", s).strip()
    return s[:limit] + ("..." if len(s) > limit else "")


def parse_date(s, tz=UTC):
    s = (s or "").strip()
    if not s:
        return None
    d = None
    try:
        d = email.utils.parsedate_to_datetime(s)
    except (TypeError, ValueError, IndexError):
        pass
    if d is None:
        for fmt in ("%m/%d/%Y %I:%M:%S %p", "%Y-%m-%d %H:%M:%S", "%d/%m/%Y %H:%M:%S"):
            try:
                d = datetime.strptime(s, fmt)
                break
            except ValueError:
                continue
    if d is None:
        try:
            d = datetime.fromisoformat(s.replace("Z", "+00:00"))
        except ValueError:
            return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=tz)
    return d.astimezone(UTC)


def _child(el, name):
    for c in el:
        if c.tag.split("}")[-1] == name:
            return c
    return None


def _all_text(el):
    """Text of an element including nested markup (`.text` stops at the first child)."""
    return "" if el is None else "".join(el.itertext())


_BARE_AMP = re.compile(rb"&(?!#?\w+;)")


def parse_feed(body, tz=UTC):
    body = body.lstrip(b"\xef\xbb\xbf \r\n\t")
    try:
        root = ET.fromstring(body)
    except ET.ParseError:  # common publisher bug: a bare "&" in a title (VnExpress Net Zero feed)
        root = ET.fromstring(_BARE_AMP.sub(b"&amp;", body))
    items = []
    for el in root.iter():
        if el.tag.split("}")[-1] not in ("item", "entry"):
            continue
        t = _child(el, "title")
        link_el = _child(el, "link")
        link = ""
        if link_el is not None:
            link = (link_el.text or "").strip() or link_el.get("href", "")
        date_el = next((c for n in ("pubDate", "published", "updated", "date")
                        if (c := _child(el, n)) is not None), None)
        desc = _child(el, "description")
        if desc is None:  # an Element without children is falsy, so no `or` here
            desc = _child(el, "summary")
        items.append({
            "title": clean_text(_all_text(t), 200),
            "link": link if link.startswith(("http://", "https://")) else "",
            "published": (d.isoformat() if (d := parse_date(date_el.text if date_el is not None else "", tz)) else None),
            "summary": clean_text(_all_text(desc)),
        })
    return items


_META = re.compile(r'<meta\s+(?:property|name)="(og:title|og:description)"\s+content="([^"]*)"', re.I)


def parse_sitemap(body, limit=40):
    """Newest article links from a news sitemap (<urlset>): [(url, 'YYYY-MM-DD'), ...] in the order given."""
    root = ET.fromstring(body.lstrip(b"\xef\xbb\xbf \r\n\t"))
    out = []
    for el in root.iter():
        if el.tag.split("}")[-1] != "url":
            continue
        loc, mod = _child(el, "loc"), _child(el, "lastmod")
        url = (loc.text or "").strip() if loc is not None else ""
        if url.count("/") > 3 or url.endswith(".html"):  # skip the home page
            out.append((url, (mod.text or "").strip()[:10] if mod is not None else ""))
    return out[:limit]


def page_meta(html):
    m = {k.lower(): unescape(v) for k, v in _META.findall(html)}
    return m.get("og:title", ""), m.get("og:description", "")


def sitemap_items(spec, body, tz):
    """For publishers whose RSS is empty (Báo Đầu tư): read the newest links from the sitemap, then each page's
    own title and description. The sitemap gives only a date, so the time is set to noon local time."""
    links = parse_sitemap(body, spec.get("max_pages", 40))
    today = datetime.now(tz).date()

    def one(pair):
        url, day = pair
        try:
            title, desc = page_meta(fetch(url, timeout=20).decode("utf-8", "replace"))
        except FetchError:
            return None
        try:
            d = min(datetime.fromisoformat(day).date(), today)  # some lastmod dates are a day ahead
        except ValueError:
            d = today
        return {"title": clean_text(title, 200), "link": url, "summary": clean_text(desc),
                "published": datetime(d.year, d.month, d.day, 12, tzinfo=tz).astimezone(UTC).isoformat()}

    with ThreadPoolExecutor(max_workers=4) as pool:
        # Some sitemap links point to removed pages that answer with a "404" page title.
        return [i for i in pool.map(one, links)
                if i and i["title"] and not re.fullmatch(r"\W*(404|not found|không tìm thấy)\W*.*", i["title"], re.I)]


def fill_summaries(items, cutoff, max_pages=30):
    """For list pages that show only headlines (itpc): read each recent article's meta description, so the
    topic words of the watches can match. Some portals escape it twice ("&amp;agrave;"), so unescape twice."""
    todo = [i for i in items if not i.get("summary")
            and datetime.fromisoformat(i["published"]) >= cutoff][:max_pages]

    def one(it):
        try:
            html = fetch(it["link"], timeout=20).decode("utf-8", "replace")
            _, desc = page_meta(html)
            if not desc:  # itpc: <meta content="..." name="description"> (content first)
                d = re.search(r'<meta[^>]+content="([^"]*)"[^>]*name="description"', html)
                desc = unescape(d.group(1)) if d else ""
            it["summary"] = clean_text(unescape(desc))
        except FetchError:
            pass

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(one, todo))


def feed(spec, snap_dir, max_age_days=3):
    tz = timezone(timedelta(hours=spec.get("utc_offset_hours", 0)))
    res = _result(spec, "feed", spec["tier"], url=spec["url"], publisher=spec["name"], owner=spec.get("owner", spec["name"]),
                  short=spec.get("short", ""), daily=spec.get("daily", True), watch_only=spec.get("watch_only", False),
                  jane=spec.get("jane_rating", ""), market=spec.get("market", ""),
                  daily_days=spec.get("daily_days", spec.get("max_age_days", max_age_days)),
                  country=spec.get("country", ""), lang=spec.get("lang", "en"),
                  source_kind=spec.get("source_kind", "media"), base_score=spec.get("base_score", 0), items=[])
    try:
        # A monthly sitemap URL carries {year} and {month}; early in a month the 3-day window may miss a few
        # stories from the month before.
        local_now = now_utc().astimezone(tz)
        url = spec["url"].format(year=local_now.year, month=local_now.month)
        res["url"] = url
        cutoff = now_utc() - timedelta(days=spec.get("max_age_days", max_age_days))
        if spec.get("format") == "chrome_page":  # no feed, needs JavaScript (ssc.gov.vn)
            dom = browser.render(url, spec.get("budget_ms", 15000))
            res["snapshot"] = save_snapshot(snap_dir, f"feed_{spec['id']}.html", dom.encode("utf-8"))
            parsed = browser.parse_portal_dom(dom, spec["base"], spec["link_re"], tz, spec.get("date_re"))
            # An article without a date on the page cannot be placed in time: leave it out, never repeat it daily.
            parsed = [i for i in parsed if i["published"]]
        elif spec.get("format") == "html_page":  # no feed, but plain HTML: no browser needed (itpc.hochiminhcity.gov.vn)
            body = fetch(url, timeout=spec.get("timeout", 40))
            res["snapshot"] = save_snapshot(snap_dir, f"feed_{spec['id']}.html", body)
            parsed = browser.parse_portal_dom(body.decode("utf-8", "replace"), spec["base"], spec["link_re"], tz,
                                              spec.get("date_re"), spec.get("strip_query", False))
            parsed = [i for i in parsed if i["published"]]  # undated sidebar links: leave out
            if spec.get("fetch_summary"):  # headline only on the list: read the article's own description
                fill_summaries(parsed, cutoff)
        else:
            body = fetch_curl(url) if spec.get("fetch") == "curl" else fetch(url)
            res["snapshot"] = save_snapshot(snap_dir, f"feed_{spec['id']}.xml", body)
            if spec.get("format") == "sitemap":
                parsed = sitemap_items(spec, body, tz)
            elif spec.get("format") == "doithoai_list":  # HCMC business dialogue portal: plain HTML list, no RSS
                from .doithoai import feed_items
                parsed = feed_items(body, tz)
            else:
                parsed = parse_feed(body, tz)
        if spec.get("strip_title_suffix"):  # Google News adds " - Publisher" to every title
            sufs = spec["strip_title_suffix"]
            for i in parsed:
                for s in ([sufs] if isinstance(sufs, str) else sufs):
                    if i["title"].endswith(s):
                        i["title"] = i["title"].removesuffix(s).strip()
                        # Google News summary = title + outlet: drop it too, or the outlet's place name
                        # (e.g. "... Truyền hình Hà Nội") would tag the story by place.
                        if i.get("summary", "").endswith(s.removeprefix(" - ").strip()):
                            i["summary"] = ""
        if spec.get("drop_titles"):  # e.g. stock-quote pages returned by a news search
            drop = re.compile(spec["drop_titles"], re.I)
            parsed = [i for i in parsed if not drop.search(i["title"])]
        if spec.get("keep_titles"):  # e.g. the list of all UK bills: keep only the ones on tax and trade
            keep = re.compile(spec["keep_titles"], re.I)
            parsed = [i for i in parsed if keep.search(i["title"])]
        items = [i for i in parsed
                 if i["title"] and (i["published"] is None or datetime.fromisoformat(i["published"]) >= cutoff)]
        res["items"] = items
        if not items:
            res["status"] = "empty"
    except (FetchError, ET.ParseError) as e:
        res.update(status="failed", error=f"{type(e).__name__}: {e}"[:200])
    return res


# ---------- Hacker News (Algolia API, tier D: lead only) ----------

def hacker_news(spec, snap_dir):
    since = int((now_utc() - timedelta(hours=spec.get("hours", 36))).timestamp())
    url = ("https://hn.algolia.com/api/v1/search_by_date?tags=story&hitsPerPage=300"
           f"&numericFilters=created_at_i>{since},points>{spec.get('min_points', 40)}")
    res = _result(spec, "hn", "D", url=url, publisher="Hacker News", items=[])
    try:
        body = fetch(url)
        res["snapshot"] = save_snapshot(snap_dir, "hn.json", body)
        for h in json.loads(body).get("hits", []):
            res["items"].append({
                "title": clean_text(h.get("title"), 200),
                "link": h.get("url") or "",
                "discussion": f"https://news.ycombinator.com/item?id={h.get('objectID')}",
                "points": h.get("points") or 0, "comments": h.get("num_comments") or 0,
                "published": h.get("created_at")})
        if not res["items"]:
            res["status"] = "empty"
    except (FetchError, ValueError) as e:
        res.update(status="failed", error=str(e))
    return res


# ---------- GitHub (gh CLI, tier D for popularity) ----------

def github_rising(spec, snap_dir):
    since = (now_utc() - timedelta(days=spec.get("days", 7))).date().isoformat()
    res = _result(spec, "github", "D", url=f"https://github.com/search?q=created%3A%3E{since}&s=stars&type=repositories",
                  publisher="GitHub", items=[])
    gh = shutil.which("gh")
    if not gh:
        res.update(status="failed", error="gh CLI not installed")
        return res
    cmd = [gh, "api", "-X", "GET", "search/repositories", "-f", f"q=created:>{since}",
           "-f", "sort=stars", "-f", "order=desc", "-f", f"per_page={spec.get('limit', 30)}"]
    try:
        out = subprocess.run(cmd, capture_output=True, timeout=60, check=True).stdout
        res["snapshot"] = save_snapshot(snap_dir, "github.json", out)
        for r in json.loads(out).get("items", []):
            created = parse_date(r.get("created_at"))
            age = max((now_utc() - created).total_seconds() / 86400, 0.5) if created else None
            res["items"].append({
                "title": r.get("full_name", ""), "link": r.get("html_url", ""),
                "summary": clean_text(r.get("description") or "", 160),
                "stars": r.get("stargazers_count", 0), "forks": r.get("forks_count", 0),
                "language": r.get("language") or "", "topics": r.get("topics") or [],
                "owner": (r.get("owner") or {}).get("login", ""),
                "published": created.isoformat() if created else None,
                "age_days": round(age, 1) if age else None})
        if not res["items"]:
            res["status"] = "empty"
    except (subprocess.SubprocessError, ValueError, OSError) as e:
        res.update(status="failed", error=f"{type(e).__name__}: {str(e)[:150]}")
    return res


# ---------- social listening via the last30days skill (tier D: leads only) ----------

LAST30DAYS = Path.home() / ".claude" / "skills" / "last30days" / "scripts" / "last30days.py"


def listening(spec, snap_dir):
    """Run one last30days listening profile with free sources only (no browser cookies)."""
    res = _result(spec, "social", "D", url="", items=[], source_status={},
                  publisher="last30days: Reddit, YouTube, Hacker News, Polymarket, GitHub")
    script = Path(spec.get("script") or LAST30DAYS)
    if not script.exists():
        res.update(status="failed", error=f"last30days skill not found at {script}")
        return res
    env = dict(os.environ, FROM_BROWSER="off")
    try:
        import certifi  # the same certificate fix as the rest of the engine
        env["SSL_CERT_FILE"] = certifi.where()
    except ImportError:
        pass
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(spec["plan"], f)
        plan_path = f.name
    cmd = [sys.executable, str(script), spec["topic"], "--emit=json", "--plan", plan_path,
           f"--days={spec.get('days', 7)}", "--save-dir="]
    if spec.get("subreddits"):
        cmd.append(f"--subreddits={spec['subreddits']}")
    try:
        out = subprocess.run(cmd, capture_output=True, timeout=spec.get("timeout", 300), env=env)
        if out.returncode != 0:
            raise ValueError(f"exit {out.returncode}: {out.stderr.decode('utf-8', 'replace')[-200:]}")
        res["snapshot"] = save_snapshot(snap_dir, f"social_{spec['id']}.json", out.stdout)
        data = json.loads(out.stdout)
        res["source_status"] = data.get("source_status", {})
        for r in data.get("results", []):
            url = r.get("url") or ""
            res["items"].append({"title": clean_text(r.get("title"), 200), "summary": clean_text(r.get("summary"), 240),
                                 "link": url if url.startswith(("http://", "https://")) else "",
                                 "platform": r.get("source", ""), "published": r.get("published_at")})
        if not res["items"]:
            res["status"] = "empty"
    except (subprocess.SubprocessError, ValueError, OSError) as e:
        res.update(status="failed", error=f"{type(e).__name__}: {str(e)[:180]}")
    finally:
        os.unlink(plan_path)
    return res


def collect_all(cfg, snap_dir, log=print, workers=6):
    """Fetch every source in parallel (FRED answers slowly, one request at a time)."""
    jobs = [("series", fred_series, s) for s in cfg["series"]]
    jobs += [("feeds", feed, s) for s in cfg["feeds"] if s.get("enabled", True)]
    if cfg.get("hacker_news", {}).get("enabled", True):
        jobs.append(("hn", hacker_news, cfg["hacker_news"]))
    if cfg.get("github", {}).get("enabled", True):
        jobs.append(("github", github_rising, cfg["github"]))
    # Slowest first (about a minute each), so they overlap with everything else.
    jobs = [("listening", listening, s) for s in cfg.get("listening", []) if s.get("enabled", True)] + jobs
    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(lambda j: (j[0], j[1](j[2], snap_dir)), jobs))
    out = {"series": [], "feeds": [], "listening": [], "hn": None, "github": None}
    for slot, r in results:  # map() keeps config order, so the page layout is stable
        n = len(r.get("points") or r.get("items") or [])
        log(f"  {r['status']:6} {slot:6} {r['id']} ({n}) {r['error']}")
        if slot in ("series", "feeds", "listening"):
            out[slot].append(r)
        else:
            out[slot] = r
    return out

"""Network watch: daily events, webinars and news about the associations and people in 1_Projects/Network.

Zero-AI and keyless. The watchlist is read from the vault every run: any note in Network/orgs/ or Network/profiles/ with the
property `watch: true` is watched (remove it, or set false, to stop).
Sources per entity:
  1. Google News RSS search (public feed; news only, never social accounts);
  2. the association's own events and news pages: new links since the last run are reported.
Public, professional information only (Network rules): nothing private is fetched or stored.
"""
import json
import re
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from html import unescape
from pathlib import Path

from .collect import clean_text, parse_feed
from .net import FetchError, fetch

UTC = timezone.utc
MAX_PER_ENTITY = 3
EVENT_WORDS = re.compile(
    r"\b(event|webinar|summit|forum|conference|workshop|seminar|masterclass|roundtable|networking|reception|"
    r"luncheon|gala|mission|dialogue|launch|agm|mou)\b|"
    r"hội thảo|diễn đàn|sự kiện|tọa đàm|toạ đàm|hội nghị|đại hội|hội chợ|triển lãm|ra mắt|ký kết|giao lưu|kết nối",
    re.I)
# Business context: a person's news counts only if it also has one of these words (keeps out namesakes,
# for example a singer with the same name). Common names (NEEDS_ORG) must name their organisation instead.
BUSINESS = re.compile(r"chủ tịch|phó chủ tịch|tổng giám đốc|giám đốc|doanh nghiệp|doanh nhân|hiệp hội|hội |đầu tư|kinh tế|"
                      r"cổ phiếu|cổ đông|thuế|năng lượng|khởi nghiệp|chairman|chairwoman|chair\b|president|ceo|director|"
                      r"business|invest|economy|startup|venture|capital|energy|tax|chamber|federation|association|trade", re.I)
# Places that must appear next to an association's acronym (an acronym alone matches other organisations).
PLACE = {"Vietnam": re.compile(r"việt nam|vietnam|tp\.? ?hcm|hồ chí minh|sài gòn|saigon|doanh nghiệp|thuế", re.I),
         "Singapore": re.compile(r"singapore|s'pore", re.I)}
# Common names: a news item counts only if it also names the person's organisation.
NEEDS_ORG = {"mark-lee", "david-low", "sharon-lim-svca", "nicholas-lee-sgtech", "kelvin-ang", "mike-nguyen",
             "lionel-tan", "patrick-lim-ace", "felicia-lim-seas", "shirley-tan-sicc", "nguyen-thi-cuc",
             "le-thi-thu-huong", "nguyen-thi-ngoc-trang", "bui-huu-tai", "phan-ngoc-anh", "amy-wee"}
SKIP_LINK = re.compile(r"(login|signin|sign-in|register|privacy|terms|cookie|cart|account|wp-admin|feed|"
                       r"facebook\.com|linkedin\.com|youtube\.com|instagram\.com|tiktok\.com|zalo\.me|twitter\.com|x\.com|"
                       r"mailto:|tel:|javascript:|#)", re.I)


# ---------- reading the vault ----------

def _front(text):
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    props = {}
    if m:
        for line in m.group(1).splitlines():
            if ":" in line and not line.startswith(" "):
                k, v = line.split(":", 1)
                props[k.strip()] = v.strip().strip('"')
    return props


def _h1(text):
    m = re.search(r"^# (.+)$", text, re.M)
    return m.group(1).strip() if m else ""


def _watched(props):
    return props.get("watch", "").lower() == "true"


def short_name(h1):
    """'SVCA: Singapore Venture ...' -> 'SVCA'; 'SingCham Vietnam (Singapore ...)' -> 'SingCham Vietnam'."""
    return re.split(r"[:(]", h1)[0].strip()


def long_name(h1):
    """'SBF: Singapore Business Federation' -> 'Singapore Business Federation'; '(...)' inside wins; '' if none."""
    m = re.search(r"\(([^)]+)\)", h1)
    if m:
        return m.group(1).strip()
    return h1.split(":", 1)[1].strip() if ":" in h1 else ""


def is_acronym(s):
    return bool(re.fullmatch(r"[A-Z][A-Z.\-]{1,6}", s))


def person_name(h1):
    """'Lê Hoàng Uyên Vy (Vy Le): Chair ...' -> ('Lê Hoàng Uyên Vy', 'Vy Le'); 'Dr Olivia Koentjoro: ...' -> 'Olivia Koentjoro'."""
    name = h1.split(":", 1)[0]
    alias = ""
    m = re.search(r"\(([^)]+)\)", name)
    if m:
        inner = m.group(1)
        name = name.replace(m.group(0), "").strip()
        if not re.search(r"SVCA|SGTech|ACE|SEAS|SICC", inner):  # '(SVCA)' is a disambiguator, not an alias
            alias = inner
    name = re.sub(r"^(Dr|Mr|Ms|Mrs|Er|Ông|Bà)\.?\s+", "", name.strip())
    return name, alias


def _line_url(text, label):
    m = re.search(rf"^- {label}: (https?://\S+)", text, re.M)
    return m.group(1) if m else ""


def load_watchlist(network_dir):
    network_dir = Path(network_dir)
    orgs, people = {}, []
    for p in sorted((network_dir / "orgs").glob("*.md")):
        text = p.read_text(encoding="utf-8")
        props = _front(text)
        if not _watched(props):
            continue
        h1 = _h1(text)
        orgs[p.stem] = {
            "slug": p.stem, "name": short_name(h1), "long": long_name(h1), "full": h1, "country": props.get("country", ""),
            "website": props.get("website", ""),
            "pages": [u for u in (_line_url(text, "Events"), _line_url(text, "Website") or props.get("website", "")) if u],
        }
    for p in sorted((network_dir / "profiles").glob("*.md")):
        text = p.read_text(encoding="utf-8")
        props = _front(text)
        if not _watched(props):
            continue
        org = re.sub(r"[\[\]]", "", props.get("works_at", ""))
        h1 = _h1(text)
        name, alias = person_name(h1)
        role = h1.split(":", 1)[1] if ":" in h1 else ""
        # Employer words from the title: 'Chair, HAWEE; Chair, PNJ' -> ['HAWEE', 'PNJ'].
        employers = [w.strip() for part in re.split(r"[;·]", role) for w in part.split(",")[1:2] if w.strip()]
        o = orgs.get(org, {})
        people.append({"slug": p.stem, "name": name, "alias": alias, "org": org, "org_name": o.get("name", ""),
                       "org_long": o.get("long", ""), "employers": employers, "country": o.get("country", "")})
    return list(orgs.values()), people


# ---------- sources ----------

def news_url(query, country):
    if country == "Vietnam":
        hl, gl, ceid = "vi", "VN", "VN:vi"
    else:
        hl, gl, ceid = "en-SG", "SG", "SG:en"
    return ("https://news.google.com/rss/search?q=" + urllib.parse.quote(query + " when:7d")
            + f"&hl={hl}&gl={gl}&ceid={ceid}")


def _norm(s):
    return re.sub(r"\s+", " ", (s or "").lower())


def _has(text, word):
    """Acronyms match case-sensitively as whole words (so 'SEAS' never matches 'seas'); other words ignore case."""
    if not word:
        return False
    if is_acronym(word):
        return re.search(rf"(?<![A-Za-z]){re.escape(word)}(?![A-Za-z])", text) is not None
    return _norm(word) in _norm(text)


def org_mentioned(item, org):
    text = item["title"] + " " + item.get("summary", "")
    if org.get("long") and _has(text, org["long"]):
        return True
    if not _has(text, org["name"]):
        return False
    place = PLACE.get(org.get("country", ""))
    return not is_acronym(org["name"]) or (place is not None and place.search(text) is not None)


def person_mentioned(item, person, strict):
    text = item["title"] + " " + item.get("summary", "")
    if not any(_has(text, n) for n in (person["name"], person.get("alias", "")) if n):
        return False
    if strict:  # common name: must name the organisation or an employer
        return any(_has(text, w) for w in [person.get("org_name"), person.get("org_long")] + person.get("employers", []) if w)
    return BUSINESS.search(text) is not None and "youtube" not in text.lower()


_A = re.compile(r'<a\s[^>]*href="([^"]+)"[^>]*>(.*?)</a>', re.I | re.S)


def page_links(html, base):
    """Links on an events or news page that stay on the same site: [(title, url)]."""
    host = urllib.parse.urlparse(base).netloc.replace("www.", "")
    out, seen = [], set()
    for href, inner in _A.findall(html):
        url = urllib.parse.urljoin(base, unescape(href)).split("#")[0]
        title = clean_text(inner, 160)
        if (len(title) < 12 or SKIP_LINK.search(href) or url in seen
                or urllib.parse.urlparse(url).netloc.replace("www.", "") != host or url.rstrip("/") == base.rstrip("/")):
            continue
        seen.add(url)
        out.append((title, url))
    return out


def kind_of(text):
    return "event" if EVENT_WORDS.search(text or "") else "update"


# ---------- run ----------

def _news_for(kind, entity, query):
    try:
        items = parse_feed(fetch(news_url(query, entity["country"]), timeout=30))
    except Exception as e:  # one failed search must not stop the watch
        return {"error": f"{type(e).__name__}: {str(e)[:100]}", "items": []}
    keep = (lambda i: org_mentioned(i, entity)) if kind == "org" else \
        (lambda i: person_mentioned(i, entity, entity["slug"] in NEEDS_ORG))
    return {"error": "", "items": [i for i in items if i["link"] and keep(i)][:MAX_PER_ENTITY]}


def _page(url):
    try:
        return {"error": "", "links": page_links(fetch(url, timeout=30).decode("utf-8", "replace"), url)}
    except FetchError as e:
        return {"error": str(e)[:100], "links": []}


def run_watch(network_dir, state_path, now=None, workers=6):
    now = now or datetime.now(UTC)
    orgs, people = load_watchlist(network_dir)
    state_path = Path(state_path)
    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {"seen": {}, "pages": {}}
    seen, pages_state = state.setdefault("seen", {}), state.setdefault("pages", {})

    jobs = []
    for o in orgs:
        q = " OR ".join(f'"{n}"' for n in (o["long"], o["name"]) if n)
        jobs.append(("org", o, q))
    for p in people:
        q = " OR ".join(f'"{n}"' for n in (p["name"], p["alias"]) if n)
        if p["slug"] in NEEDS_ORG and p["org_name"]:
            q = f'({q}) "{p["org_long"] or p["org_name"]}"'
        jobs.append(("person", p, q))
    page_urls = sorted({u for o in orgs for u in o["pages"]})

    with ThreadPoolExecutor(max_workers=workers) as pool:
        news = list(pool.map(lambda j: _news_for(*j), jobs))
        pages = dict(zip(page_urls, pool.map(_page, page_urls)))

    found, problems = [], []
    for (kind, ent, _q), res in zip(jobs, news):
        if res["error"]:
            problems.append(f"news search for {ent['name']}: {res['error']}")
        for i in res["items"]:
            if i["link"] in seen:
                continue
            seen[i["link"]] = now.date().isoformat()
            found.append({"who": ent["slug"], "who_kind": kind, "name": ent["name"], "title": i["title"],
                          "link": i["link"], "published": i["published"], "source": "news",
                          "kind": kind_of(i["title"] + " " + i.get("summary", ""))})
    org_by_page = {u: o for o in orgs for u in o["pages"]}
    for url, res in pages.items():
        o = org_by_page[url]
        if res["error"]:
            problems.append(f"{o['name']} page {url}: {res['error']}")
            continue
        known = set(pages_state.get(url, []))
        first_time = url not in pages_state
        pages_state[url] = sorted(known | {u for _t, u in res["links"]})[-400:]
        if first_time:  # the first visit only records the baseline; otherwise every menu link looks new
            continue
        for title, link in res["links"]:
            if link in known or link in seen:
                continue
            seen[link] = now.date().isoformat()
            found.append({"who": o["slug"], "who_kind": "org", "name": o["name"], "title": title, "link": link,
                          "published": None, "source": "website", "kind": kind_of(title + " " + link)})

    # Several runs on one day add up in the same note instead of replacing it.
    days = state.setdefault("days", {})
    today = days.setdefault(now.date().isoformat(), [])
    today.extend(found)
    cutoff = (now - timedelta(days=60)).date().isoformat()
    state["seen"] = {k: v for k, v in seen.items() if v >= cutoff}
    state["days"] = {d: v for d, v in days.items() if d >= (now - timedelta(days=14)).date().isoformat()}
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    return {"date": now.date().isoformat(), "orgs": len(orgs), "people": len(people), "pages": len(page_urls),
            "items": today, "new": len(found), "problems": problems}


TIP = {
    "event": "Check the date and register, or ask the association for an invitation; a good moment to meet the leader in person.",
    "update_person": "Send a short congratulation or comment that links their news to the SG–VN corridor (Claude drafts, Jane sends).",
    "update_org": "Use it as an opener with the association's contact, or share it with a one-line view on LinkedIn.",
}


def render_note(rep):
    lines = ["---", "type: project", "PARA: Projects", "status: active", "tags: [network, network-watch, daily]",
             f"created: {rep['date']}", f"updated: {rep['date']}", "---",
             f"# Network watch {rep['date']}", "",
             f"Watching {rep['orgs']} associations ({rep['pages']} web pages) and {rep['people']} people from "
             "[[associations-hcmc-singapore]]. New items since the last run only. Public, professional news; "
             "headlines are **unverified** until you open the source.", ""]
    groups = [("Events and webinars", [i for i in rep["items"] if i["kind"] == "event"]),
              ("People in the news", [i for i in rep["items"] if i["kind"] != "event" and i["who_kind"] == "person"]),
              ("Association updates", [i for i in rep["items"] if i["kind"] != "event" and i["who_kind"] == "org"])]
    for head, items in groups:
        lines += [f"## {head} ({len(items)})", ""]
        if not items:
            lines += ["Nothing new.", ""]
            continue
        for i in items:
            when = f" · {i['published'][:10]}" if i["published"] else ""
            src = "association website" if i["source"] == "website" else "news"
            lines.append(f"- **[[{i['who']}|{i['name']}]]**: [{i['title']}]({i['link']}) ({src}{when})")
        tip = TIP["event"] if head.startswith("Events") else TIP["update_person" if head.startswith("People") else "update_org"]
        lines += ["", f"*How to engage:* {tip}", ""]
    if rep["problems"]:
        lines += ["## Could not read", ""] + [f"- {p}" for p in rep["problems"]] + [""]
    lines += ["Related: [[network-map]] · [[network-insight]] · [[deal-pipeline]]", ""]
    return "\n".join(lines)

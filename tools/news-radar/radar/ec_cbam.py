"""EC CBAM watch: official CBAM news from the European Commission, every run.

Sources (config `ec_cbam` in sources.json):
  - feeds: EC RSS feeds (DG TAXUD, DG CLIMA, press releases); only CBAM items are kept.
  - lists: the DG TAXUD news list filtered on CBAM (dated links).
  - pages: official CBAM pages without a feed (legislation, price, communication). The page text is
    compared with the last run; every new line is an item. The first visit only records a baseline.

Each item is matched against the CBAM roadmap milestones (config `milestones`). An item that touches a
milestone is "Roadmap impact": Claude must analyse it in the roadmap note (Impact log), and the
item stays "analysis pending" until its id appears there. No AI is used here (cost $0).
"""
import hashlib
import json
import re
import urllib.parse
from datetime import datetime, timedelta, timezone
from html import unescape
from pathlib import Path

from .collect import clean_text, parse_feed
from .net import FetchError, fetch

UTC = timezone.utc
KEEP_DAYS = 365
CBAM_WORDS = re.compile(r"\bCBAM\b|carbon border|border adjustment", re.I)
_BLOCK = re.compile(r"</(?:p|li|h[1-6]|td|tr|div|dd|dt|section|article)>|<br\s*/?>", re.I)
_DROP = re.compile(r"<(script|style|nav|header|footer|form)\b.*?</\1>", re.I | re.S)
_HREF = re.compile(r'<a\s[^>]*href="([^"]+)"', re.I)
_A = re.compile(r'<a\s[^>]*href="([^"]+)"[^>]*>(.*?)</a>', re.I | re.S)
_NOISE = re.compile(r"^(download|last update|share this page|related links|print|subscribe|follow us|©)|"
                    r"cookie|javascript", re.I)


def _id(*parts):
    return hashlib.sha1("|".join(parts).encode()).hexdigest()[:10]


def _main(html):
    i, j = html.find("<main"), html.find("</main>")
    return _DROP.sub(" ", html[i:j] if i >= 0 and j > i else html)


def page_lines(html, base):
    """Text blocks of the main part of a page: [(text, first link or page url)]. Short and boilerplate lines skipped."""
    out, seen = [], set()
    for block in _BLOCK.split(_main(html)):
        text = clean_text(block, 400)
        if len(text) < 25 or _NOISE.search(text) or text in seen:
            continue
        seen.add(text)
        m = _HREF.search(block)
        link = urllib.parse.urljoin(base, unescape(m.group(1))).split("#")[0] if m else base
        out.append((text, link if link.startswith(("http://", "https://")) else base))
    return out


def list_items(html, base, pattern):
    """Dated news list (DG TAXUD news filtered on CBAM): [{title, link, published}]."""
    pat = re.compile(pattern)
    out, seen = [], set()
    for href, inner in _A.findall(_main(html)):
        if not pat.search(href):
            continue
        link = urllib.parse.urljoin(base, unescape(href)).split("#")[0]
        title = clean_text(inner, 200)
        if link in seen or len(title) < 12:
            continue
        seen.add(link)
        m = re.search(r"(20\d\d-\d\d-\d\d)_\w+$", link)
        out.append({"title": title, "link": link, "published": m.group(1) + "T12:00:00+00:00" if m else None, "summary": ""})
    return out


def _has(text, word):
    return re.search(r"(?<!\w)" + re.escape(word) + r"(?!\w)", text, re.I) is not None


def classify(text, cfg):
    """Milestones touched and change words found. Impact = a milestone is touched."""
    hits = [m for m in cfg.get("milestones", []) if any(_has(text, w) for w in m["words"])]
    changes = sorted({w for w in cfg.get("change_words", []) if _has(text, w)})
    if hits:
        level = "Roadmap impact"
    elif changes and CBAM_WORDS.search(text):
        level = "Check"  # a CBAM change word without a known milestone: may be a new topic
    else:
        level = "Info"
    return {"level": level, "milestones": [m["id"] for m in hits], "milestone_labels": [m["label"] for m in hits],
            "changes": changes}


def analysed_ids(roadmap_note):
    """Item ids Claude has already analysed: any `ec-xxxxxxxxxx` written in the roadmap note."""
    try:
        return set(re.findall(r"\bec-([0-9a-f]{10})\b", Path(roadmap_note).read_text(encoding="utf-8")))
    except OSError:
        return set()


def _load(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"items": {}, "pages": {}}


def run(cfg, state_path, roadmap_note, now=None):
    """Collect, compare with the last run, classify. Returns the report dict and saves the state."""
    now = now or datetime.now(UTC)
    state = _load(state_path)
    items, pages, problems, new = state.setdefault("items", {}), state.setdefault("pages", {}), [], 0
    max_age = timedelta(days=cfg.get("max_age_days", 45))

    def add(source, title, link, published, summary="", kind="news"):
        nonlocal new
        iid = _id(link, title) if kind == "page" else _id(link or title)
        if iid in items:
            return
        if kind == "news" and published:
            try:
                if now - datetime.fromisoformat(published) > max_age:
                    return
            except ValueError:
                pass
        c = classify(f"{title} {summary}", cfg)
        items[iid] = {"id": iid, "source": source, "title": title, "link": link, "published": published, "summary": summary[:300],
                      "kind": kind, "first_seen": now.isoformat(timespec="seconds"), **c}
        new += 1

    for f in cfg.get("feeds", []):
        try:
            for i in parse_feed(fetch(f["url"], timeout=30)):
                if f.get("all") or CBAM_WORDS.search(f"{i['title']} {i['summary']}"):
                    add(f["short"], i["title"], i["link"], i["published"], i["summary"])
        except Exception as e:  # one EC source down must not stop the others
            problems.append(f"{f['short']}: {type(e).__name__}: {str(e)[:80]}")
    for li in cfg.get("lists", []):
        try:
            for i in list_items(fetch(li["url"], timeout=30).decode("utf-8", "replace"), li["url"], li["link_pattern"]):
                add(li["short"], i["title"], i["link"], i["published"])
        except FetchError as e:
            problems.append(f"{li['short']}: {e}")
    for p in cfg.get("pages", []):
        try:
            lines = page_lines(fetch(p["url"], timeout=30).decode("utf-8", "replace"), p["url"])
        except FetchError as e:
            problems.append(f"{p['short']}: {e}")
            continue
        if not lines:
            problems.append(f"{p['short']}: no text found (page layout changed?)")
            continue
        hashes = {_id(t) for t, _ in lines}
        old = pages.get(p["url"])
        if old is not None:
            for text, link in lines:
                if _id(text) not in old["lines"]:
                    add(p["short"], text, link, None, kind="page")
        pages[p["url"]] = {"lines": sorted(hashes), "checked": now.isoformat(timespec="seconds"),
                           "baseline": old["baseline"] if old else now.isoformat(timespec="seconds")}

    cutoff = now - timedelta(days=KEEP_DAYS)
    for k in [k for k, v in items.items() if datetime.fromisoformat(v["first_seen"]) < cutoff]:
        del items[k]
    Path(state_path).parent.mkdir(parents=True, exist_ok=True)
    Path(state_path).write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")

    done = analysed_ids(roadmap_note)
    rows = sorted(items.values(), key=lambda x: (x.get("published") or x["first_seen"]), reverse=True)
    for r in rows:
        r["status"] = ("analysed" if r["id"] in done else "analysis pending") if r["level"] == "Roadmap impact" else ""
    today = now.date().isoformat()
    return {"date": today, "new": new, "items": rows, "problems": problems,
            "today": [r for r in rows if r["first_seen"][:10] == today],
            "pending": [r for r in rows if r["status"] == "analysis pending"],
            "pages": [{"name": p["short"], "url": p["url"], "baseline": pages.get(p["url"], {}).get("baseline")}
                      for p in cfg.get("pages", [])]}


def _row(r):
    tag = r["level"] + (f" · {r['status']}" if r["status"] else "")
    ms = f" · milestones: {', '.join(r['milestone_labels'])}" if r["milestone_labels"] else ""
    ch = f" · change words: {', '.join(r['changes'])}" if r["changes"] else ""
    when = (r.get("published") or "")[:10] or f"new on page {r['first_seen'][:10]}"
    return f"- `ec-{r['id']}` **{r['title']}** ({r['source']}, {when}; {tag}{ms}{ch}) · [source]({r['link']})"


def render_note(rep, roadmap_link="cbam-roadmap"):
    lines = ["---", "type: raw", "PARA: Projects", "status: active", "tags: [cbam, news-radar, ec-watch]",
             f"updated: {rep['date']}", "---", "", "# EC CBAM watch (European Commission, official)", "",
             "Written by News Radar on every run; do not edit (it is rewritten). Official EC sources only: tier A, "
             "**Official** = proves what the Commission published, not how it applies to a client. Legal effect: check "
             "EUR-Lex before use.", "",
             f"**Roadmap impact** = touches a milestone in [[{roadmap_link}]]. Claude analyses each one in the roadmap's "
             "Impact log (five lenses, what changes in the playbook, calculator and client messages); the item shows "
             "*analysis pending* until its `ec-` id is written there. **Check** = CBAM change word, no known milestone. "
             "**Info** = no roadmap effect found by the rules.", "",
             f"## Analysis pending ({len(rep['pending'])})", ""]
    lines += [_row(r) for r in rep["pending"]] or ["- None."]
    lines += ["", f"## New today ({len(rep['today'])})", ""]
    lines += [_row(r) for r in rep["today"]] or ["- Nothing new from the Commission today."]
    lines += ["", "## All EC CBAM items (last 12 months, newest first)", ""]
    lines += [_row(r) for r in rep["items"]] or ["- None yet."]
    lines += ["", "## Pages compared every run", ""]
    lines += [f"- [{p['name']}]({p['url']}) (baseline {(p['baseline'] or 'not yet')[:10]})" for p in rep["pages"]]
    if rep["problems"]:
        lines += ["", "## Not read today", ""] + [f"- {p}" for p in rep["problems"]]
    return "\n".join(lines) + "\n"

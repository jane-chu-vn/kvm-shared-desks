"""Green grants watch: grants, calls, prizes and sponsorships for ESG and climate projects.

Sources (config `grants` in sources.json):
  - feeds: funder feeds (GEAPP, PIDG, Earthshot, ...) and grant lists (fundsforNGOs). A feed with
    `strict: true` keeps an item only if it has a call word AND a green word AND an eligible place.
    Other feeds keep items with a call word or a money word.
  - pages: funders' "apply" or "grants" pages without a feed, compared with the last run (first visit = baseline).

Each item is tagged: call type, topic, place. "Apply check" = an open call (call word) that names an
eligible place (Vietnam, Singapore, ASEAN, Asia, global, developing countries). Eligibility, amounts and
deadlines are read from headlines: always confirm on the funder's page. No AI (cost $0).
"""
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .collect import parse_feed
from .ec_cbam import _id, _load, page_lines
from .net import FetchError, fetch

UTC = timezone.utc
KEEP_DAYS = 120
_MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December"
_DEADLINE = re.compile(rf"(?:deadline|apply by|closes?|closing date|due)[:\s]*(?:on\s)?(\d{{1,2}}\s(?:{_MONTHS})\s20\d\d|(?:{_MONTHS})\s\d{{1,2}},?\s20\d\d)", re.I)


def _words(ws):
    return re.compile(r"(?<!\w)(?:" + "|".join(re.escape(w) for w in ws) + r")(?!\w)", re.I) if ws else None


VN_ENTERPRISE, VN_CHECK = "VN enterprise", "VN eligible · check applicant"
LEVELS = {VN_ENTERPRISE: 0, VN_CHECK: 1, "Open call": 2, "Funder news": 3}


def tag(text, cfg):
    """Call type, places, applicant type and level. A call is eligible for a Vietnamese enterprise when it names
    Vietnam or a region that includes Vietnam (cfg `vn_eligible`), names companies (or is a tender firms bid for),
    and is not limited to NGOs."""
    calls = _words(cfg["call_words"])
    green = _words(cfg["green_words"])
    money = _words(cfg.get("money_words", []))
    places = [p for p, ws in cfg["places"].items() if _words(ws).search(text)]
    topics = [t for t, ws in cfg.get("topics", {}).items() if _words(ws).search(text)]
    is_call = bool(calls.search(text))
    firms = bool(_words(cfg.get("enterprise_words", [])) and _words(cfg["enterprise_words"]).search(text))
    tender = bool(_words(cfg.get("tender_words", [])) and _words(cfg["tender_words"]).search(text))
    ngo_only = not firms and bool(_words(cfg.get("ngo_only_words", [])) and _words(cfg["ngo_only_words"]).search(text))
    eligible = [p for p in places if p in cfg.get("vn_eligible", [])]
    applicant = "enterprises" if firms else ("firms bid (tender)" if tender else ("NGOs only" if ngo_only else "not stated"))
    if is_call and eligible and (firms or tender):
        level = VN_ENTERPRISE
    elif is_call and eligible and not ngo_only:
        level = VN_CHECK
    elif is_call:
        level = "Open call"
    else:
        level = "Funder news"
    dl = _DEADLINE.search(text)
    return {"level": level, "is_call": is_call, "green": bool(green.search(text)), "money": bool(money and money.search(text)),
            "places": places, "vn_eligible": eligible, "applicant": applicant, "topics": topics, "deadline": dl.group(1) if dl else ""}


def keep(t, strict):
    if strict:
        return t["is_call"] and t["green"] and bool(t["places"])
    return t["is_call"] or t["money"]


def run(cfg, state_path, now=None):
    now = now or datetime.now(UTC)
    state = _load(state_path)
    items, pages, problems, new = state.setdefault("items", {}), state.setdefault("pages", {}), [], 0
    max_age = timedelta(days=cfg.get("max_age_days", 21))

    def add(source, title, link, published, summary="", kind="news", strict=False, funder="", context=""):
        nonlocal new
        iid = _id(link, title) if kind == "page" else _id(link or title)
        if iid in items:
            return
        if published:
            try:
                if now - datetime.fromisoformat(published) > max_age:
                    return
            except ValueError:
                pass
        t = tag(f"{title} {summary} {context}", cfg)  # context: words a national funder's items imply (place, applicant)
        if kind == "news" and not keep(t, strict):
            return
        if kind == "page" and not (t["is_call"] or t["money"] or t["green"]):
            return  # a new line on a funder page with no call, money or green word is layout noise
        items[iid] = {"id": iid, "source": source, "funder": funder or source, "title": title, "link": link, "published": published,
                      "summary": summary[:300], "kind": kind, "context": context, "first_seen": now.isoformat(timespec="seconds"), **t}
        new += 1

    for f in cfg.get("feeds", []):
        try:
            for i in parse_feed(fetch(f["url"], timeout=30)):
                add(f["short"], i["title"], i["link"], i["published"], i["summary"], strict=f.get("strict", False), funder=f.get("funder", ""), context=f.get("context", ""))
        except Exception as e:  # one funder down must not stop the others
            problems.append(f"{f['short']}: {type(e).__name__}: {str(e)[:80]}")
    for p in cfg.get("pages", []):
        try:
            lines = page_lines(fetch(p["url"], timeout=30).decode("utf-8", "replace"), p["url"])
        except FetchError as e:
            problems.append(f"{p['short']}: {e}")
            continue
        if not lines:
            problems.append(f"{p['short']}: no text found (page layout changed?)")
            continue
        old = pages.get(p["url"])
        if old is not None:
            for text, link in lines:
                if _id(text) not in old["lines"]:
                    add(p["short"], text, link, None, kind="page", funder=p.get("funder", ""), context=p.get("context", ""))
        pages[p["url"]] = {"lines": sorted({_id(t) for t, _ in lines}), "checked": now.isoformat(timespec="seconds"),
                           "baseline": old["baseline"] if old else now.isoformat(timespec="seconds")}

    cutoff = now - timedelta(days=KEEP_DAYS)
    for k in [k for k, v in items.items() if datetime.fromisoformat(v["first_seen"]) < cutoff]:
        del items[k]
    Path(state_path).parent.mkdir(parents=True, exist_ok=True)
    Path(state_path).write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")

    for r in items.values():  # re-tag stored items, so a change of words applies to old items too
        r.update(tag(f"{r['title']} {r.get('summary', '')} {r.get('context', '')}", cfg))
    rows = sorted(items.values(), key=lambda x: (x.get("published") or x["first_seen"]), reverse=True)
    rows.sort(key=lambda x: (LEVELS[x["level"]], -("Vietnam" in x["places"])))
    today = now.date().isoformat()
    return {"date": today, "new": new, "items": rows, "problems": problems,
            "today": [r for r in rows if r["first_seen"][:10] == today],
            "apply": [r for r in rows if r["level"] in (VN_ENTERPRISE, VN_CHECK)],
            "alert": [r for r in rows if r["level"] in (VN_ENTERPRISE, VN_CHECK) and r["first_seen"][:10] == today],
            "sources": [f["short"] for f in cfg.get("feeds", [])] + [p["short"] for p in cfg.get("pages", [])]}


def _row(r):
    bits = [r["funder"], (r.get("published") or "")[:10] or f"new on page {r['first_seen'][:10]}", r["level"]]
    if r["places"]:
        bits.append("place: " + ", ".join(r["places"]))
    bits.append("applicant: " + r.get("applicant", "not stated"))
    if r["topics"]:
        bits.append("topic: " + ", ".join(r["topics"]))
    if r["deadline"]:
        bits.append(f"deadline (from text): {r['deadline']}")
    return f"- **{r['title']}** ({'; '.join(bits)}) · [source]({r['link']})"


def render_note(rep):
    lines = ["---", "type: raw", "PARA: Projects", "status: active", "tags: [grants, esg, news-radar]",
             f"updated: {rep['date']}", "---", "", "# Green grants watch: grants, calls and sponsorships for ESG projects", "",
             "Written by News Radar on every run; do not edit (it is rewritten). **VN enterprise** = open call that names Vietnam "
             "or a region that includes Vietnam (ASEAN, Southeast Asia, Mekong, Asia, developing countries) AND names companies, "
             "SMEs or startups, or is a tender that firms bid for. **VN eligible · check applicant** = same place rule, applicant "
             "type not stated (NGO-only calls are left out). Eligibility, amounts and deadlines "
             "come from headlines: **confirm on the funder's page** before planning. Claude checks fit with Innohype, "
             "Innohype Partners and KVM when you ask (who may apply, co-funding, deadline).", "",
             f"## Open for Vietnamese enterprises ({len(rep['apply'])})", ""]
    lines += [_row(r) for r in rep["apply"]] or ["- None open right now."]
    lines += ["", f"## New today ({len(rep['today'])})", ""]
    lines += [_row(r) for r in rep["today"]] or ["- Nothing new today."]
    lines += ["", "## All items (last 4 months)", ""]
    lines += [_row(r) for r in rep["items"] if r not in rep["apply"]] or ["- None yet."]
    lines += ["", "## Sources", "", ", ".join(rep["sources"])]
    if rep["problems"]:
        lines += ["", "## Not read today", ""] + [f"- {p}" for p in rep["problems"]]
    return "\n".join(lines) + "\n"

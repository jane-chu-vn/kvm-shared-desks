"""Event radar: finds forums, summits, conferences and webinars (coming up, today, just held) and says which ones
Jane should attend, consider or follow up.

Zero-AI and keyless, like the rest of the radar. Candidates come from every feed the radar already reads, from the
network watch (your associations' event pages) and from Google News searches set in `event_radar.searches`.
Each event gets a date (read from the text), a status and a fit score built from written rules in
config/sources.json → `event_radar`: topics that matter to Innohype, places, who speaks, the audience, whether the
organiser is in your network and how many outlets cover it. The reasons are shown next to every decision.
Events are remembered across runs (data/event_radar.json), so an event announced weeks ahead stays on the calendar.
"""
import hashlib
import json
import re
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from .analyze import _named, _named_lead, _tokens, norm_title
from .collect import parse_feed
from .net import fetch

MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
_MON = (r"(january|jan|february|feb|march|mar|april|apr|may|june|jun|july|jul|august|aug|september|sept|sep|"
        r"october|oct|november|nov|december|dec)\.?(?![a-z])")
_D = r"(\d{1,2})(?:st|nd|rd|th)?"
_RANGE = r"(?:\s*(?:[-–]|đến|và|to|and)\s*\d{1,2}(?:st|nd|rd|th)?)?"
# Each pattern gives (day, month, year or None). Numeric dates need a lead word ("ngày 5/11") or a year,
# so fractions such as "1/3 dân số" are not read as dates.
DATE_PATTERNS = [
    ("dmy", re.compile(r"(?<![\d/.])(\d{1,2})" + _RANGE + r"\s*[/.]\s*(\d{1,2})\s*[/.]\s*(20\d{2})(?!\d)")),
    ("dm", re.compile(r"(?:(?<!\w)(?:ngày|từ|hôm|vào|đến|tới|on|from)\s*|\()(\d{1,2})" + _RANGE
                      + r"\s*[/.]\s*(\d{1,2})(?![\d/.])", re.I)),
    ("vi", re.compile(r"ngày\s*(\d{1,2})" + _RANGE + r"\s*tháng\s*(\d{1,2})(?:\s*(?:năm|/)\s*(20\d{2}))?", re.I)),
    ("en_dm", re.compile(r"(?<!\d)" + _D + _RANGE + r"\s+" + _MON + r"(?:,?\s+(20\d{2}))?(?![a-z])", re.I)),
    ("en_md", re.compile(r"(?<![a-z])" + _MON + r"\s+" + _D + _RANGE + r"(?:,?\s+(20\d{2}))?(?!\d)", re.I)),
]
TODAY_WORDS = re.compile(r"hôm nay|sáng nay|chiều nay|tối nay|\btoday\b|this morning", re.I)
TOMORROW_WORDS = re.compile(r"ngày mai|\btomorrow\b", re.I)
IN_DAYS = re.compile(r"(\d{1,2})\s*ngày nữa|\bin (\d{1,2}) days\b", re.I)
FUTURE_WORDS = re.compile(r"sẽ diễn ra|sắp diễn ra|sẽ được tổ chức|sẽ tổ chức|chuẩn bị tổ chức|mời tham dự|đăng ký tham dự|"
                          r"will be held|will take place|to be held|upcoming|register now|registration|save the date|call for", re.I)
PAST_WORDS = re.compile(r"đã diễn ra|vừa diễn ra|đã tổ chức|vừa tổ chức|khép lại|bế mạc|took place|was held|concluded", re.I)
REGISTER_WORDS = re.compile(r"đăng ký|register|registration|rsvp|ticket|vé tham dự", re.I)
ONLINE_WORDS = re.compile(r"webinar|trực tuyến|online|virtual|livestream", re.I)


def _ymd(y, m, d):
    try:
        return date(y, m, d)
    except ValueError:
        return None


def find_dates(text, anchor):
    """All event dates named in the text. A date without a year takes the year that puts it closest after the
    article (from 45 days before to 330 days after)."""
    out = []
    for kind, pat in DATE_PATTERNS:
        for m in pat.finditer(text):
            g = m.groups()
            if "may" in (g[0], g[1]):  # lower-case "may" is the verb, not the month
                continue
            if kind == "en_md":
                mon, day, year = MONTHS[g[0][:3].lower()], int(g[1]), g[2]
            elif kind == "en_dm":
                day, mon, year = int(g[0]), MONTHS[g[1][:3].lower()], g[2]
            else:
                day, mon, year = int(g[0]), int(g[1]), (g[2] if len(g) > 2 else None)
            if not (1 <= mon <= 12 and 1 <= day <= 31):
                continue
            if year:
                d = _ymd(int(year), mon, day)
            else:
                d = next((c for y in (anchor.year - 1, anchor.year, anchor.year + 1)
                          if (c := _ymd(y, mon, day)) and -45 <= (c - anchor).days <= 330), None)
            if d:
                out.append(d)
    for m in IN_DAYS.finditer(text):
        out.append(anchor + timedelta(days=int(m.group(1) or m.group(2))))
    if TOMORROW_WORDS.search(text):
        out.append(anchor + timedelta(days=1))
    elif TODAY_WORDS.search(text):
        out.append(anchor)
    return sorted(set(out))


def event_status(text, published, today):
    """('upcoming' | 'today' | 'past' | 'upcoming?' | 'reported', date or None)."""
    anchor = published or today
    dates = find_dates(text, anchor)
    future = [d for d in dates if d >= today]
    if future:
        d = future[0]
        return ("today" if d == today else "upcoming"), d
    if dates:
        return "past", dates[-1]
    if FUTURE_WORDS.search(text) and not PAST_WORDS.search(text):
        return "upcoming?", None
    return "reported", None


def _local_day(iso, tz):
    if not iso:
        return None
    return datetime.fromisoformat(iso).astimezone(timezone(timedelta(hours=tz))).date()


# ---------- scoring ----------

def score_event(text, spec, speakers, network_orgs, outlets, status):
    """Fit score with readable reasons. Returns (score, topic labels, reasons, speaker labels, rank, places)."""
    reasons, topics, pts = [], [], 0.0
    topic_pts = 0.0
    for label, t in spec["topics"].items():
        if any(_named(w, text) for w in t["words"]):
            topics.append(label)
            topic_pts += t["weight"]
    topic_pts = min(topic_pts, spec.get("topic_cap", 6))
    if topics:
        reasons.append(f"topic: {', '.join(topics)} (+{topic_pts:g})")
    pts += topic_pts
    places = [p for p, v in spec["places"].items() if any(_named(w, text) for w in v["words"])]
    weights = [spec["places"][p]["weight"] for p in places]
    if ONLINE_WORDS.search(text):
        places.append("Online")
        weights.append(spec.get("online_weight", 1))
    place_pts = max(weights, default=0)
    if places:
        reasons.append(f"place: {', '.join(places)} (+{place_pts:g})")
    pts += place_pts
    found = [(lab, wt) for lab, wt, ns in speakers if any(_named_lead(n, text) for n in ns)]
    rank = max((wt for _, wt in found), default=0)
    if found:
        sp = round(rank / 4, 1)
        reasons.append(f"speakers: {', '.join(lab for lab, _ in found)} (+{sp:g})")
        pts += sp
    aud = [w for w in spec.get("audience", []) if _named(w, text)]
    if aud:
        reasons.append(f"audience: {', '.join(aud[:3])} (+1)")
        pts += 1
    orgs = [o for o in network_orgs if o and _named(o, text)]
    if orgs:
        reasons.append(f"organiser or partner in your network: {', '.join(orgs[:2])} (+2)")
        pts += 2
    prio = [o for o in spec.get("organisers", []) if _named(o, text)]
    if prio:
        w = spec.get("organiser_weight", 2)
        reasons.append(f"priority organiser (GIZ, VCCI, donors...): {', '.join(prio[:2])} (+{w:g})")
        pts += w
    if outlets > 1:
        b = min(0.5 * (outlets - 1), 1.5)
        reasons.append(f"{outlets} outlets (+{b:g})")
        pts += b
    if status in ("upcoming", "upcoming?") and REGISTER_WORDS.search(text):
        reasons.append("registration open (+0.5)")
        pts += 0.5
    return round(pts, 1), topics, reasons, [lab for lab, _ in found], rank, places


def decide(ev, spec):
    """Attend / Consider / Follow up / skip, with the next action."""
    th = spec["thresholds"]
    # Only events in a place you can reach (your places or online) are worth a trip or a follow-up.
    if not ev["topics"] or not ev["places"]:
        return "skip"
    if ev["status"] in ("upcoming", "upcoming?"):
        if ev["score"] >= th["attend"]:
            return "Attend"
        if ev["score"] >= th["consider"]:
            return "Consider"
        return "skip"
    # Today is too late to register: treat it like a big event just held.
    if ev["score"] >= th["follow_up"] and (ev["rank"] >= 7 or ev["outlets"] >= 3):
        return "Follow up"
    return "skip"


def action(ev, spec, today):
    goals = [spec["topics"][t].get("goal", "") for t in ev["topics"] if spec["topics"][t].get("goal")]
    goal = goals[0] if goals else "meet people relevant to Innohype"
    who = f" Meet: {', '.join(ev['speakers'][:3])}." if ev["speakers"] else ""
    if ev["decision"] == "Attend":
        if not ev.get("date"):
            when = " Find the date and the registration page."
        elif (ev["date"] - today).days <= 3:
            when = " It is in the next 3 days: register today or ask the organiser for an invitation."
        else:
            when = f" Register before {(ev['date'] - timedelta(days=3)).isoformat()}."
        return f"Goal: {goal}.{who}{when} After: post a 3-line take as Diễm Chu."
    if ev["decision"] == "Consider":
        return f"Check the programme and speakers; worth it if you can {goal}.{who}"
    lead = "On today" if ev["status"] == "today" else "It happened"
    return f"{lead}: message a speaker or the organiser, ask for the slides, or share a one-line view (goal: {goal})."


# ---------- collecting candidates ----------

def search_url(q, country, days):
    hl, gl, ceid = ("vi", "VN", "VN:vi") if country == "VN" else ("en-SG", "SG", "SG:en")
    return f"https://news.google.com/rss/search?q={urllib.parse.quote(q + f' when:{days}d')}&hl={hl}&gl={gl}&ceid={ceid}"


def _search(s, days):
    try:
        items = parse_feed(fetch(search_url(s["q"], s.get("country", "VN"), days), timeout=30))
        return s, items, ""
    except Exception as e:  # one failed search must not stop the radar
        return s, [], f"{type(e).__name__}: {str(e)[:80]}"


def _publisher(item, fallback):
    # Google News titles end with " - Publisher".
    head, sep, pub = item["title"].rpartition(" - ")
    return (pub.strip(), head.strip()) if sep and fallback == "Google News" and 2 <= len(pub) <= 40 else (fallback, item["title"])


def candidates(feeds, network, spec, workers=6):
    """Items that name an event: from the radar's feeds, the network watch and the event searches."""
    ev_word = re.compile(r"(?<!\w)(?:" + "|".join(re.escape(w) for w in spec["event_words"]) + r")(?!\w)", re.I)
    out, problems = [], []
    for f in feeds:
        for it in f["items"]:
            if ev_word.search(it["title"]):
                out.append({**it, "publisher": f["publisher"], "owner": f.get("owner") or f["publisher"], "via": "feed"})
    for it in (network or {}).get("items", []):
        if it.get("kind") == "event":
            out.append({"title": it["title"], "summary": "", "link": it["link"], "published": it.get("published"),
                        "publisher": it["name"], "owner": it["name"], "via": "network", "network_org": it["name"]})
    searches = spec.get("searches", [])
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for s, items, err in pool.map(lambda s: _search(s, spec.get("search_days", 30)), searches):
            if err:
                problems.append(f"search '{s['q']}': {err}")
            for it in items:
                pub, title = _publisher(it, "Google News")
                if ev_word.search(title):
                    out.append({**it, "title": title, "summary": "", "publisher": pub, "owner": pub, "via": "search"})
    return out, problems


# ---------- the calendar ----------

def _key(title, event_names):
    for label, names in event_names.items():
        if any(_named(n, title) for n in names):
            return "event:" + label
    return "title:" + norm_title(title)


# Words every event headline shares; they say nothing about which event it is.
_GENERIC = {"diễn", "đàn", "thảo", "nghị", "ngày", "quốc", "tháng", "chức", "forum", "summit", "conference", "event",
            "events", "webinar", "hội", "trực", "tuyến", "2026", "2027", "nam", "việt", "vietnam", "singapore"}


def _same(a_title, b_title):
    ta, tb = _tokens(a_title) - _GENERIC, _tokens(b_title) - _GENERIC
    return len(ta & tb) >= 3 and len(ta & tb) / max(len(ta | tb), 1) >= 0.4


def update_calendar(cands, store, spec, events_watch, network_orgs, today, tz=7):
    """Merge today's candidates into the remembered calendar and score every event again."""
    names = (events_watch or {}).get("events", {})
    speakers = (events_watch or {}).get("speakers", [])
    excl = [w.lower() for w in spec.get("exclude", [])]
    evs = store.setdefault("events", {})
    for c in cands:
        text = f"{c['title']} {c.get('summary', '')}"
        if any(w in text.lower() for w in excl) or not c.get("link"):
            continue
        key = _key(c["title"], names)
        if key.startswith("title:"):
            key = next((k for k, e in evs.items() if k.startswith("title:") and _same(e["title"], c["title"])), key)
        e = evs.setdefault(key, {"title": c["title"], "event": key[6:] if key.startswith("event:") else "",
                                 "first_seen": today.isoformat(), "refs": [], "texts": []})
        e["last_seen"] = today.isoformat()
        if c["link"] not in {r["link"] for r in e["refs"]}:
            e["refs"].append({"publisher": c["publisher"], "owner": c["owner"], "title": c["title"], "link": c["link"],
                              "published": c.get("published"), "via": c["via"]})
            e["texts"] = (e["texts"] + [text[:300]])[-40:]
        if c.get("network_org"):
            e["network_org"] = c["network_org"]
        st, d = event_status(text, _local_day(c.get("published"), tz), today)
        # A dated mention beats an undated one; a later article can move or confirm the date.
        if d and (not e.get("date") or st in ("upcoming", "today")):
            e["date"] = d.isoformat()
    shown = []
    for key, e in list(evs.items()):
        d = date.fromisoformat(e["date"]) if e.get("date") else None
        last = date.fromisoformat(e["last_seen"])
        # Forget past events after a week, and undated ones not seen for two weeks.
        if (d and (today - d).days > 7) or (not d and (today - last).days > 14):
            del evs[key]
            continue
        text = " ".join(e["texts"])
        if d:
            status = "today" if d == today else "upcoming" if d > today else "past"
        else:
            status = "upcoming?" if FUTURE_WORDS.search(text) and not PAST_WORDS.search(text) else "reported"
        outlets = len({r["owner"] for r in e["refs"]})
        orgs = network_orgs + ([e["network_org"]] if e.get("network_org") else [])
        score, topics, reasons, sp, rank, places = score_event(text, spec, speakers, orgs, outlets, status)
        ev = {**{k: v for k, v in e.items() if k != "texts"}, "key": key, "date": d, "status": status, "score": score,
              "topics": topics, "reasons": reasons, "speakers": sp, "rank": rank, "places": places, "outlets": outlets}
        ev["decision"] = decide(ev, spec)
        if ev["decision"] != "skip":
            ev["action"] = action(ev, spec, today)
            shown.append(ev)
    order = {"Attend": 0, "Consider": 1, "Follow up": 2}
    shown.sort(key=lambda x: (order[x["decision"]], x["date"] or date.max, -x["score"]))
    return shown


def run(feeds, network, cfg, state_path, now, network_orgs=(), tz=7):
    spec = cfg.get("event_radar")
    if not spec:
        return None
    today = now.astimezone(timezone(timedelta(hours=tz))).date()
    state_path = Path(state_path)
    store = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}
    cands, problems = candidates(feeds, network, spec)
    events_watch = next((w for w in cfg.get("watches", []) if w["id"] == "events"), None)
    shown = update_calendar(cands, store, spec, events_watch, list(network_orgs), today, tz)
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(json.dumps(store, ensure_ascii=False, indent=1), encoding="utf-8")
    return {"date": today.isoformat(), "events": shown, "candidates": len(cands), "remembered": len(store.get("events", {})),
            "searches": len(spec.get("searches", [])), "problems": problems,
            "counts": {k: sum(1 for e in shown if e["decision"] == k) for k in ("Attend", "Consider", "Follow up")}}


# ---------- outputs ----------

def to_ics(er):
    """Calendar file with the dated Attend and Consider events (all-day), to import or subscribe to."""
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//News Radar//Event radar//EN", "CALSCALE:GREGORIAN"]
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    esc = lambda s: re.sub(r"([,;\\])", r"\\\1", s or "").replace("\n", "\\n")
    for e in er["events"]:
        if e["decision"] not in ("Attend", "Consider") or not e["date"]:
            continue
        uid = hashlib.sha1(e["key"].encode()).hexdigest()[:16]
        d = e["date"]
        lines += ["BEGIN:VEVENT", f"UID:{uid}@news-radar", f"DTSTAMP:{stamp}", f"DTSTART;VALUE=DATE:{d:%Y%m%d}",
                  f"DTEND;VALUE=DATE:{d + timedelta(days=1):%Y%m%d}",
                  f"SUMMARY:{esc('[' + e['decision'] + '] ' + (e['event'] or e['title']))}",
                  f"URL:{e['refs'][0]['link']}",
                  f"DESCRIPTION:{esc(e['action'] + chr(10) + 'Why: ' + '; '.join(e['reasons']) + chr(10) + 'Date read from news: check the organiser.')}",
                  "END:VEVENT"]
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"


def _when(e):
    if e["date"]:
        return {"today": "TODAY", "upcoming": e["date"].strftime("%a %d %b %Y"), "past": "held " + e["date"].strftime("%d %b")}[e["status"]]
    return "date to confirm" if e["status"] == "upcoming?" else "recently reported"


def render_note(er):
    lines = ["---", "type: project", "PARA: Projects", "status: active", "tags: [network, event, event-radar]",
             f"updated: {er['date']}", "---", f"# Event radar {er['date']}", "",
             "Events to attend, consider or follow up, chosen by written rules (topics, place, speakers, audience, your network, "
             "coverage). **Dates are read from news headlines: confirm on the organiser's page before you book.** "
             "Calendar file: `news-radar/data/site/events.ics`. Rules: `news-radar/config/sources.json` → `event_radar`.", ""]
    for dec, tip in (("Attend", "High fit and coming up"), ("Consider", "Coming up, medium fit"),
                     ("Follow up", "Big event that just happened: use it for outreach")):
        items = [e for e in er["events"] if e["decision"] == dec]
        lines += [f"## {dec} ({len(items)})", f"*{tip}.*", ""]
        if not items:
            lines += ["Nothing today.", ""]
        for e in items:
            r = e["refs"][0]
            lines.append(f"- **{_when(e)} · {e['event'] or e['title']}** (score {e['score']:g}; {e['outlets']} outlet(s))")
            if e["event"]:
                lines.append(f"  - Headline: [{r['title']}]({r['link']}) · {r['publisher']}")
            else:
                lines.append(f"  - Source: [{r['publisher']}]({r['link']})")
            lines.append(f"  - Why: {'; '.join(e['reasons'])}")
            lines.append(f"  - Next: {e['action']}")
        lines.append("")
    if er["problems"]:
        lines += ["Could not read: " + "; ".join(er["problems"]), ""]
    lines.append("Related: [[network-map]] · [[siew-switch-2026-targets]] · [[deal-pipeline]]")
    return "\n".join(lines) + "\n"

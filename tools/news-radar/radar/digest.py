"""Weekly topic digests (for example "Điểm tin Net Zero"), in the style Jane shares with others.

Feeds only hold the last day or two of articles, so matching items are collected day by day into
a per-week state file and the digest is rebuilt on every run. The ➡️ line is the source's own lead
text (no AI): it is a summary written by the publisher, not checked by us.
"""
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .analyze import _tokens, first_sentence, keyword_hits
from .extract import amounts, categorize, geography


def iso_week(now, tz_hours):
    local = now.astimezone(timezone(timedelta(hours=tz_hours)))
    year, week, _ = local.isocalendar()
    monday = (local - timedelta(days=local.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
    return year, week, local, monday


def same_story(a, b, min_shared=3, min_jaccard=0.35):
    ta, tb = _tokens(a), _tokens(b)
    shared = ta & tb
    return len(shared) >= min_shared and len(shared) / max(len(ta | tb), 1) >= min_jaccard


def pick_emoji(text, rules):
    for emoji, words in rules:  # whole words only: "EV" must not match "review"
        if keyword_hits(text, {w: w for w in words}):
            return emoji
    return "🌱"


def build_digest(spec, feeds, state_dir, now, tz_hours=7):
    year, week, local, monday = iso_week(now, tz_hours)
    state_path = Path(state_dir) / f"{spec['id']}-{year}-W{week:02d}.json"
    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {"items": {}}
    wanted = set(spec["feeds"])
    for f in feeds:
        if f["id"] not in wanted or f["status"] != "ok":
            continue
        for it in f["items"]:
            if not it["link"] or it["link"] in state["items"]:
                continue
            pub = datetime.fromisoformat(it["published"]) if it["published"] else now
            if pub < monday:  # belongs to an earlier week
                continue
            # Title + first sentence only: some publishers append teasers for other articles to the summary.
            text = f"{it['title']} {first_sentence(it.get('summary', ''))}"
            if keyword_hits(text, {x: x for x in spec.get("exclude", [])}):
                continue
            hits = {t for t, _ in keyword_hits(text, {t: t for t in spec["terms"].get(f["lang"], [])})}
            weak = set(spec.get("weak_terms", []))
            score = sum(0.5 if h in weak else 1 for h in hits)
            if score < spec.get("min_score", 1):
                continue
            score += 1 if re.search(r"Việt Nam|Vietnam", text) else 0
            state["items"][it["link"]] = {
                "title": it["title"], "link": it["link"], "lead": first_sentence(it.get("summary", "")),
                "source": f.get("short") or f["publisher"], "lang": f["lang"], "published": pub.isoformat(), "score": score,
                "hits": sorted(hits), "emoji": pick_emoji(it["title"], spec.get("emoji_rules", []))}
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")

    stories = merge_stories(state["items"].values(), spec)
    per_source, chosen = {}, []
    limits = {"vi": spec.get("max_items", 14), "en": spec.get("max_international", 5)}
    taken = {"vi": 0, "en": 0}
    for x in stories:  # Vietnamese first (merge_stories sorts them first), then international
        lang = "en" if x.get("lang") == "en" else "vi"
        if taken[lang] >= limits[lang] or per_source.get(x["source"], 0) >= spec.get("per_source_max", 8):
            continue
        per_source[x["source"]] = per_source.get(x["source"], 0) + 1
        taken[lang] += 1
        chosen.append(x)
    prev_path = Path(state_dir) / "{}-{}-W{:02d}.json".format(spec["id"], *(monday - timedelta(days=7)).isocalendar()[:2])
    prev = merge_stories(json.loads(prev_path.read_text(encoding="utf-8"))["items"].values(), spec) if prev_path.exists() else None
    return {"id": spec["id"], "title": spec["title"], "year": year, "week": week,
            "updated": local.strftime("%d/%m/%Y"), "items": chosen, "collected": len(state["items"]),
            "sources": sorted({x["source"] for x in state["items"].values()}),
            "dashboard": dashboard(stories, prev, monday, local, spec)}


def merge_stories(items, spec):
    """All items of a week, with the same story from several outlets merged, best first, tagged for management views."""
    stories = []
    # Vietnamese news first (Jane's priority), then by strength, then newest.
    order = lambda x: (x.get("lang", "vi") == "en", -x["score"], -datetime.fromisoformat(x["published"]).timestamp())  # noqa: E731
    for x in sorted(items, key=order):
        twin = next((c for c in stories if c.get("lang") == x.get("lang", "vi") and same_story(c["title"], x["title"])), None)
        if twin:  # the same story from another outlet: credit the outlet, do not repeat the story
            if x["source"] not in twin["sources"]:
                twin["sources"].append(x["source"])
            continue
        text = f"{x['title']} {x['lead']}"
        cat, cat_emoji = categorize(text, spec.get("categories", []))
        lang = x.get("lang", "vi")
        stories.append({**x, "lang": lang, "sources": [x["source"]], "category": cat, "category_emoji": cat_emoji,
                        "geo": geography(x["title"], lang), "amounts": amounts(text, lang)})
    return stories


def dashboard(stories, prev, monday, local, spec):
    order = {c["name"]: i for i, c in enumerate(spec.get("categories", []))}
    emoji = {c["name"]: c["emoji"] for c in spec.get("categories", [])}
    count = lambda xs, key: {k: sum(1 for x in xs if x[key] == k) for k in {x[key] for x in xs}}  # noqa: E731
    now_c, prev_c = count(stories, "category"), (count(prev, "category") if prev is not None else {})
    cats = sorted(set(now_c) | set(prev_c), key=lambda k: (-now_c.get(k, 0), order.get(k, 99)))
    days = []
    for i in range(7):
        d = (monday + timedelta(days=i)).date()
        n = sum(1 for x in stories if datetime.fromisoformat(x["published"]).astimezone(local.tzinfo).date() == d)
        days.append({"date": d.isoformat(), "label": ["T2", "T3", "T4", "T5", "T6", "T7", "CN"][i], "count": n,
                     "future": d > local.date()})
    mentioned = [{"title": x["title"], "link": x["link"], "sources": x["sources"], **a} for x in stories for a in x["amounts"]]
    totals = {}
    for a in mentioned:
        totals[a["kind"]] = totals.get(a["kind"], 0) + a["value"]
    return {"total": len(stories), "prev_total": len(prev) if prev is not None else None,
            "categories": [{"name": k, "emoji": emoji.get(k, "🌱"), "count": now_c.get(k, 0),
                            "prev": prev_c.get(k) if prev is not None else None} for k in cats],
            "days": days, "geo": count(stories, "geo"), "amounts": mentioned, "totals": totals,
            "multi_source": sum(1 for x in stories if len(x["sources"]) > 1), "stories": stories}


def render_text(d):
    """Vietnamese news first, in Vietnamese; international news after, in its original English (no translation)."""
    lines = [f"{d['title']} – TUẦN {d['week']}/{d['year']}", f"📅 Cập nhật ngày: {d['updated']}", "", "⸻", ""]
    if not d["items"]:
        lines.append("Chưa có bài phù hợp trong tuần này.")
    shown_intl = False
    for x in d["items"]:
        if x.get("lang") == "en" and not shown_intl:
            lines += ["🌐 QUỐC TẾ (bản gốc tiếng Anh)", ""]
            shown_intl = True
        lines += [f"{x['emoji']} {x['title']}", f"🔗 {x['link']}",
                  f"➡️ {x['lead'] or 'Mở link để đọc bài gốc.'} ({', '.join(x.get('sources') or [x['source']])})", ""]
    lines += ["⸻", f"Tổng hợp tự động bởi News Radar từ {len(d['sources'])} nguồn ({', '.join(d['sources'])}). "
                   "Dòng ➡️ là đoạn mở đầu của bài gốc, chưa được kiểm chứng; mở link để đọc đầy đủ."]
    return "\n".join(lines) + "\n"


def render_note(d, text):
    today = datetime.strptime(d["updated"], "%d/%m/%Y").date().isoformat()
    return "\n".join(["---", "type: raw", "PARA: Projects", "status: active", f"tags: [news-radar, digest, {d['id']}]",
                      f"created: {today}", f"updated: {today}", "---", "",
                      f"# {d['title'].replace(chr(34), '')} tuần {d['week']}/{d['year']}", "",
                      f"{len(d['items'])} bài được chọn trong {d['collected']} bài phù hợp đã thu thập tuần này. "
                      "Bản để sao chép:", "", "```text", text.rstrip(), "```", ""])

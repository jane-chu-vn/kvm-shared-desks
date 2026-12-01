"""Turn collected data into: macro tiles, rule-based alerts, scored news, tech radar, Top 5.

No AI here: every number is read from a source file, every label follows written rules.
"""
import re
from datetime import date, datetime, timedelta, timezone

SEVERITY_RANK = {"critical": 4, "serious": 3, "warning": 2, "info": 1}

# Written criteria, so a label means the same thing every day (plan: trust checklist item 3).
TRUST = {
    "A": ("Confirmed", "primary source: official data or an official announcement"),
    "B": ("Plausible", "one reputable outlet; not action-grade alone (needs a primary source or a second independent outlet)"),
    "C": ("Unverified", "encyclopedia or aggregator: a pointer to find the primary source"),
    "D": ("Unverified", "lead only: popularity or social signal, not evidence"),
}


OFFICIAL = ("Official", "official outlet: proves what the authority said or decided, not that its claims are true; "
                        "performance claims still need a data check")


def trust(tier, official_text=False):
    label, basis = OFFICIAL if (tier == "A" and official_text) else TRUST.get(tier, TRUST["D"])
    return {"tier": tier, "label": label, "basis": basis, "action_grade": tier == "A"}


# ---------- macro tiles ----------

def series_stats(res, spec, spark_days=120):
    pts = res.get("points") or []
    if not pts:
        return None
    last_d, last_v = pts[-1]
    cutoff = (date.fromisoformat(last_d) - timedelta(days=spark_days)).isoformat()

    def change(n):
        if len(pts) <= n:
            return None
        old = pts[-1 - n][1]
        return {"from_date": pts[-1 - n][0], "abs": round(last_v - old, 4),
                "pct": round((last_v / old - 1) * 100, 2) if old else None}

    return {"id": spec["id"], "name": spec["name"], "unit": spec.get("unit", ""),
            "decimals": spec.get("decimals", 2), "change_mode": spec.get("change_mode", "abs"),
            "group": spec.get("group", ""), "date": last_d, "value": last_v,
            "chg_short": change(spec.get("short_window", 5)), "chg_long": change(spec.get("long_window", 20)),
            "short_label": spec.get("short_label", "5 obs"), "long_label": spec.get("long_label", "20 obs"),
            "spark": [p for p in pts if p[0] >= cutoff],
            "ref": series_ref(res)}


def series_ref(res):
    return {"tier": "A", "publisher": res.get("publisher"), "title": res["name"], "link": res.get("page"),
            "data_url": res.get("url"), "published": (res.get("points") or [[None]])[-1][0],
            "retrieved": res.get("retrieved"), "snapshot": res.get("snapshot"),
            "check": "value read directly from the source file" if res.get("points") else "not checked"}


# ---------- alert rules (watchlist) ----------

def _fmt(v, d=2):
    return f"{v:,.{d}f}"


def evaluate_triggers(tiles, triggers):
    alerts = []
    for t in triggers:
        tile = tiles.get(t["series"])
        if not tile:
            continue
        v, d = tile["value"], tile["decimals"]
        n = t.get("window", 5)
        hist = tile.get("_all") or []
        old = hist[-1 - n][1] if len(hist) > n else None
        old_date = hist[-1 - n][0] if len(hist) > n else None
        hit, detail = False, ""
        rule, th = t["rule"], t.get("threshold", 0)
        if rule == "level_above" and v >= th:
            hit, detail = True, f"{_fmt(v, d)}{tile['unit']} on {tile['date']} (threshold {th})"
        elif rule == "level_below" and v <= th:
            hit, detail = True, f"{_fmt(v, d)}{tile['unit']} on {tile['date']} (threshold {th})"
        elif old is not None and rule == "any_change" and abs(v - old) > 1e-9:
            hit, detail = True, f"from {_fmt(old, d)} ({old_date}) to {_fmt(v, d)} ({tile['date']})"
        elif old is not None and rule == "change_abs" and abs(v - old) >= th:
            hit, detail = True, f"{v - old:+.{d}f} {tile['unit'].strip() or 'points'} since {old_date} (now {_fmt(v, d)})"
        elif old not in (None, 0) and rule == "change_pct" and abs(v / old - 1) * 100 >= th:
            hit, detail = True, f"{(v / old - 1) * 100:+.1f}% since {old_date} (now {_fmt(v, d)}{tile['unit']})"
        elif old is not None and rule == "sign_change" and (v >= 0) != (old >= 0):
            hit, detail = True, f"from {_fmt(old, d)} ({old_date}) to {_fmt(v, d)} ({tile['date']})"
        if hit:
            alerts.append({"kind": "alert", "id": t["id"], "title": t["title"], "severity": t["severity"],
                           "detail": detail, "decision": t.get("decision", ""), "desks": t.get("desks", []),
                           "would_change": t.get("would_change", ""), "trust": trust("A"),
                           "refs": [tile["ref"]], "score": 100 + SEVERITY_RANK[t["severity"]] * 10})
    return sorted(alerts, key=lambda a: -a["score"])


# ---------- news scoring ----------

def keyword_hits(text, terms):
    hits = []
    for term, topic in terms.items():
        # Whole-word match, but only on word-character edges: "raises $" must still match "raises $10m".
        pat = (r"(?<!\w)" if term[:1].isalnum() else "") + re.escape(term) + (r"(?!\w)" if term[-1:].isalnum() else "")
        if re.search(pat, text, re.IGNORECASE):
            hits.append((term, topic))
    return hits


def _recency_weight(published, now):
    if not published:
        return 0.5
    age_h = (now - datetime.fromisoformat(published)).total_seconds() / 3600
    return 1.0 if age_h <= 24 else 0.7 if age_h <= 48 else 0.4


def norm_title(t):
    return re.sub(r"[^\w]+", " ", t.lower()).strip()[:70]


def score_news(feeds, kw, now=None):
    now = now or datetime.now(timezone.utc)
    tier_w = {"A": 3, "B": 2, "C": 1, "D": 1}
    seen, out = set(), []
    for f in feeds:
        terms_hi = kw.get(f["lang"], {}).get("high", {})
        terms_md = kw.get(f["lang"], {}).get("medium", {})
        noise = kw.get(f["lang"], {}).get("noise", [])
        for it in f["items"]:
            key = norm_title(it["title"])
            if key in seen:
                continue
            seen.add(key)
            text = f"{it['title']} {it.get('summary', '')}"
            hi, md = keyword_hits(text, terms_hi), keyword_hits(text, terms_md)
            if any(n.lower() in it["title"].lower() for n in noise):
                hi = []
            raw = min(len(hi), 2) * 3 + min(len(md), 3)
            # Jane's trusted outlets rank a little higher; their truth label does not change (one outlet = Plausible).
            weight = tier_w.get(f["tier"], 1) + (0.5 if f.get("jane") == "trusted" else 0)
            score = round(raw * weight * _recency_weight(it["published"], now), 1)
            # A source whose every post matters (HCMC business dialogue) shows even without a keyword hit;
            # base_score is kept low so it never reaches Top 5 on its own.
            score = max(score, f.get("base_score", 0))
            topics = sorted({t for _, t in hi + md})
            out.append({"kind": "news", "title": it["title"], "summary": it.get("summary", ""),
                        "topics": topics, "high": bool(hi), "score": score, "pinned": bool(f.get("base_score")), "country": f["country"],
                        "lang": f["lang"], "source_kind": f["source_kind"], "trust": trust(f["tier"], official_text=True),
                        "refs": [{"tier": f["tier"], "publisher": f["publisher"], "jane": f.get("jane", ""), "title": it["title"],
                                  "link": it["link"], "published": it["published"], "retrieved": f["retrieved"],
                                  "snapshot": f.get("snapshot"), "check": "headline read from the feed file"}]})
    return sorted(out, key=lambda x: -x["score"])


def first_sentence(text, limit=230):
    text = re.sub(r"^\([^)]{2,30}\)\s*[-–]\s*", "", text or "").strip()  # drop "(Chinhphu.vn) - " style prefixes
    m = re.match(r"(.{40,}?[.!?])(\s|$)", text)
    s = m.group(1) if m else text
    return s if len(s) <= limit else s[:limit].rsplit(" ", 1)[0] + "..."


# ---------- topic watches (M&A) and two-outlet corroboration ----------

_STOP = {"with", "from", "that", "this", "will", "into", "over", "after", "says", "said", "their", "have", "more",
         "than", "about", "deal", "stake", "acquire", "acquires", "acquisition", "million", "billion", "company",
         "group", "shares", "những", "trong", "được", "doanh", "nghiệp", "công", "cổ", "phần"}


def watch_hits(text, lang, watch):
    low = text.lower()
    if any(x.lower() in low for x in watch.get("exclude", [])):
        return []
    return [t for t, _ in keyword_hits(text, {t: t for t in watch["terms"].get(lang, [])})]


def _tokens(title):
    return {w for w in re.findall(r"\w+", title.lower()) if len(w) >= 4 and w not in _STOP and not w.isdigit()}


def corroborate(items, min_shared=3, min_jaccard=0.35):
    """Merge reports of the same story from different outlets. Two independent tier-B outlets make an
    item action-grade (plan: evidence standard). Outlets with the same owner count as one."""
    merged, used = [], set()
    for i, a in enumerate(items):
        if i in used:
            continue
        ta, pubs, owners = _tokens(a["title"]), {a["refs"][0]["publisher"]}, {a["refs"][0]["owner"]}
        for j in range(i + 1, len(items)):
            b = items[j]
            if j in used:
                continue
            if a.get("event") and b.get("event") == a["event"]:
                # Same named event (a forum, a summit): one entry, one reference per outlet,
                # the outlet's other headlines on the event listed as "related".
                used.add(j)
                if b["refs"][0]["publisher"] in pubs:
                    a.setdefault("related", []).append(b["refs"][0])
                else:
                    a["refs"].append(b["refs"][0])
                    pubs.add(b["refs"][0]["publisher"])
                    owners.add(b["refs"][0]["owner"])
                for k in ("speakers", "places", "companies"):
                    a[k] = list(dict.fromkeys(a.get(k, []) + b.get(k, [])))
                a["rank"] = max(a.get("rank", 0), b.get("rank", 0))
                continue
            if b["lang"] != a["lang"] or b["refs"][0]["publisher"] in pubs:
                continue
            tb = _tokens(b["title"])
            shared = ta & tb
            if len(shared) >= min_shared and len(shared) / len(ta | tb) >= min_jaccard:
                a["refs"].append(b["refs"][0])
                pubs.add(b["refs"][0]["publisher"])
                owners.add(b["refs"][0]["owner"])
                used.add(j)
        tiers = [r["tier"] for r in a["refs"]]
        if "A" not in tiers and tiers.count("B") >= 2 and len(owners) >= 2:
            a["trust"] = {"tier": "B", "label": "Plausible", "action_grade": True,
                          "basis": f"{len(owners)} independent outlets (different owners) report it; still check the company filing"}
        elif len(pubs) > 1:
            a["trust"] = {**a["trust"], "basis": a["trust"]["basis"] + "; the other outlets share an owner, so they count as one"}
        merged.append(a)
    return merged


def watch_items(feeds, watch, now=None, limit=12, areas=None):
    now = now or datetime.now(timezone.utc)
    seen, out = set(), []
    focus, companies = watch.get("focus", {}), watch.get("companies", [])
    for f in feeds:
        if watch.get("langs") and f["lang"] not in watch["langs"]:
            continue
        # Trade watch: its own market feeds need no Vietnam mention; all other feeds must name a market in the headline.
        own = f.get("id") in watch.get("own_feeds", [])
        for it in f["items"]:
            # Topic words: title + first sentence (some feeds append teasers for other articles).
            # Location: the whole summary, because a place is often named only in the second sentence.
            text = f"{it['title']} {first_sentence(it.get('summary', ''))}"
            hits = watch_hits(text, f["lang"], watch)
            full = f"{it['title']} {it.get('summary', '')}"
            # Local outlets also reprint global wire stories, so being published in Singapore is not
            # enough: the text must name a place, a local market marker or a known local company.
            names = watch.get("places", []) + watch.get("markers", []) + watch.get("local_names", [])
            in_scope = f["lang"] == "vi" or watch.get("any_place") or any(
                re.search(r"(?<!\w)" + re.escape(p) + r"(?!\w)", full, re.I) for p in names)
            # CBAM watch: some words matter wherever the story is (an EU CBAM rule hits every Vietnamese exporter).
            in_scope = in_scope or any(h in watch.get("global_terms", []) for h in hits)
            in_scope = in_scope or own
            # Corridor watch: the story must name both sides (for example Singapore AND Vietnam).
            # A Vietnamese-language story counts as naming Vietnam ("lang_counts_as": {"vi": "Vietnam"}).
            given = watch.get("lang_counts_as", {}).get(f["lang"])
            if any(lab != given and not any(_named(n, full) for n in grp) for lab, grp in watch.get("require", {}).items()):
                in_scope = False
            key = norm_title(it["title"])
            if not hits or not in_scope or key in seen:
                continue
            seen.add(key)
            # Politics watch: which focus places the story names, and which big companies appear in it.
            # A company named in political news is a lead to follow, not proof of a relationship.
            # Capital-city names appear in many national stories, so some places count only in the headline.
            places = [lab for lab, ns in focus.items()
                      if any(_named(n, it["title"] if lab in watch.get("focus_title_only", []) else text) for n in ns)]
            if own:
                places = [f["market"]] if f.get("market") else places
            elif watch.get("own_feeds") and not places:
                continue
            firms = [c for c in companies if _named(c, full)]
            # Events watch: who speaks or attends shows how big an event is; a named event groups its stories.
            ranks = [(lab, wt) for lab, wt, ns in watch.get("speakers", []) if any(_named_lead(n, full) for n in ns)]
            event = next((lab for lab, ns in watch.get("events", {}).items() if any(_named(n, full) for n in ns)), "")
            out.append({"kind": "watch", "title": it["title"], "summary": it.get("summary", ""), "matched": hits,
                        "places": places, "companies": firms, "speakers": [lab for lab, _ in ranks],
                        "rank": max((wt for _, wt in ranks), default=0), "event": event,
                        "areas": tag_areas(text, areas) if (areas and watch.get("tag_areas")) else [],
                        "country": f["country"], "lang": f["lang"], "published": it["published"],
                        "trust": trust(f["tier"], official_text=True),
                        "refs": [{"tier": f["tier"], "publisher": f["publisher"], "jane": f.get("jane", ""), "owner": f.get("owner") or f["publisher"],
                                  "title": it["title"], "link": it["link"], "published": it["published"],
                                  "retrieved": f["retrieved"], "snapshot": f.get("snapshot"),
                                  "check": "headline read from the feed file"}]})
    out = sorted(out, key=lambda x: x["published"] or "", reverse=True)
    if watch.get("sort") == "rank":
        out.sort(key=lambda x: (-x["rank"], x["lang"] != "vi"))  # the best-attended headline leads its event
    out = corroborate(out)
    newest = lambda x: -(datetime.fromisoformat(x["published"]).timestamp() if x["published"] else 0)
    if watch.get("sort") == "rank":
        out.sort(key=lambda x: (-x["rank"], -len(x["refs"]), x["lang"] != "vi", newest(x)))
    else:
        out.sort(key=lambda x: (x["lang"] != "vi", not x["places"], not x["companies"], not x["trust"]["action_grade"], newest(x)))
    cap = watch.get("market_cap")
    if cap:  # one busy market (the US) must not push the others off the page
        out.sort(key=newest)
        out.sort(key=lambda x: not any(_named(n, f"{x['title']} {x['summary']}") for n in watch.get("places", [])))
        out.sort(key=lambda x: x["refs"][0]["tier"] != "A")  # official first, so the cap keeps official items
        count, kept = {}, []
        for x in out:
            m = (x["places"] or [""])[0]
            count[m] = count.get(m, 0) + 1
            if count[m] <= cap:
                kept.append(x)
        out = kept
    return out[:watch.get("limit", limit)]


def _named(name, text):
    return re.search(r"(?<!\w)" + re.escape(name) + r"(?!\w)", text, re.I) is not None


_DEPUTY = re.compile(r"(?:phó|deputy|vice)[\s-]+$", re.I)


def _named_lead(name, text):
    """Like _named, but "Phó Thủ tướng" or "Deputy Governor" does not count as the Prime Minister or the Governor."""
    return any(not _DEPUTY.search(text[:m.start()])
               for m in re.finditer(r"(?<!\w)" + re.escape(name) + r"(?!\w)", text, re.I))


def event_top_picks(top, watches, cfg_watches, n=5):
    """A big event (several independent outlets, senior speakers) enters Top 5, replacing the weakest news pick."""
    for spec in cfg_watches:
        need = spec.get("top5_min_outlets")
        w = next((x for x in watches if x["id"] == spec["id"]), None)
        if not need or not w:
            continue
        for x in w["items"]:
            owners = {r["owner"] for r in x["refs"]}
            if len(owners) < need or x["rank"] < spec.get("top5_min_rank", 0) or any(t["title"] == x["title"] for t in top):
                continue
            pick = {**x, "kind": "news", "high": True, "score": 0, "source_kind": "media",
                    "topics": ([f"Event: {x['event']}"] if x["event"] else []) + x["places"]
                              + ([f"Speakers: {', '.join(x['speakers'])}"] if x["speakers"] else [])
                              + [f"{len(owners)} independent outlets"]}
            if len(top) < n:
                top.append(pick)
            elif top[-1]["kind"] == "news":
                top[-1] = pick
            break
    return top


def social_leads(listening, watches):
    """Keep only social posts that really match the watch they belong to; report how many were dropped."""
    by_id = {w["id"]: w for w in watches}
    out = []
    for r in listening:
        w = by_id.get(r.get("watch_id"))
        kept = []
        for it in r["items"]:
            text = f"{it['title']} {it.get('summary', '')}"
            if w and (watch_hits(text, "en", w) or watch_hits(text, "vi", w)):
                kept.append({**it, "trust": trust("D")})
        out.append({"name": r["name"], "status": r["status"], "error": r["error"], "total": len(r["items"]),
                    "kept": kept, "source_status": r.get("source_status", {}), "retrieved": r["retrieved"],
                    "watch": w["title"] if w else ""})
    return out


# ---------- tech radar ----------

def tag_areas(text, areas):
    return [a for a, terms in areas.items() if keyword_hits(text, {t: a for t in terms})]


def hn_radar(hn, areas, per_area=4):
    if not hn or hn["status"] != "ok":
        return {}
    by_area = {a: [] for a in areas}
    for it in sorted(hn["items"], key=lambda i: -i["points"]):
        for a in tag_areas(it["title"], areas):
            if len(by_area[a]) < per_area:
                by_area[a].append({**it, "trust": trust("D")})
    return by_area


FREE_BAIT = re.compile(r"\b(free|无需|免费|no (login|key|api key))\b.*\b(model|api|gpt|claude|deepseek|kimi|key|登录)", re.I)


def github_radar(gh, areas, top=12):
    if not gh or gh["status"] != "ok":
        return []
    owners = {}
    for r in gh["items"]:
        owners[r["owner"]] = owners.get(r["owner"], 0) + 1
    out = []
    for r in gh["items"][:top]:
        flags = []
        if r["age_days"] and r["stars"] / r["age_days"] > 1500:
            flags.append(f"very fast star growth (~{r['stars'] / r['age_days']:,.0f} stars/day)")
        if r["forks"] > r["stars"]:
            flags.append("more forks than stars")
        if FREE_BAIT.search(f"{r['title']} {r['summary']}"):
            flags.append("promises free access to paid models: possible bait")
        if owners.get(r["owner"], 0) >= 3:
            flags.append(f"one owner has {owners[r['owner']]} repos in this list")
        out.append({**r, "flags": flags, "areas": tag_areas(f"{r['title']} {r['summary']} {' '.join(r['topics'])}", areas),
                    "trust": trust("D")})
    return out


# ---------- Top 5 ----------

def top_five(alerts, news, min_news_score=6, n=5):
    picks = list(alerts[:n])
    for it in news:
        if len(picks) >= n:
            break
        if it["high"] and it["score"] >= min_news_score:
            picks.append(it)
    return picks


def coverage(collected):
    rows = []
    for r in (collected["series"] + collected["feeds"] + collected.get("listening", [])
              + [x for x in (collected["hn"], collected["github"]) if x]):
        n = len(r.get("points") or r.get("items") or [])
        rows.append({"name": r["name"], "kind": r["kind"], "tier": r["tier"], "status": r["status"],
                     "count": n, "error": r["error"]})
    return rows


def _daily_view(f, now):
    """A feed kept for a week (for digests) still shows only its recent items in the daily sections."""
    days = f.get("daily_days")
    if not days:
        return f
    cutoff = now - timedelta(days=days)
    return {**f, "items": [i for i in f["items"] if not i["published"] or datetime.fromisoformat(i["published"]) >= cutoff]}


def _extra(collected, w, now):
    """Weekly-only feeds that a watch also reads (for example the ESG feeds of the Net Zero digest)."""
    return [_daily_view(f, now) for f in collected["feeds"]
            if f["status"] == "ok" and not f.get("daily", True) and f["id"] in w.get("extra_feeds", [])]


def build_report(cfg, watch, collected, now=None):
    now = now or datetime.now(timezone.utc)
    specs = {s["id"]: s for s in cfg["series"]}
    tiles = {}
    for res in collected["series"]:
        st = series_stats(res, specs[res["id"]])
        if st:
            st["_all"] = res["points"]
            tiles[res["id"]] = st
    alerts = evaluate_triggers(tiles, watch["triggers"])
    # Feeds marked "daily": false only feed the weekly digests, not the daily sections.
    daily_feeds = [_daily_view(f, now) for f in collected["feeds"] if f["status"] == "ok" and f.get("daily", True)]
    # Feeds marked "watch_only" (the politics feeds) feed the topic watches only, not Top 5 or the Vietnam list.
    news = score_news([f for f in daily_feeds if not f.get("watch_only")], watch["keywords"], now)
    for t in tiles.values():
        t.pop("_all", None)
    cov = coverage(collected)
    ok_feeds = daily_feeds
    watches = cfg.get("watches", [])
    listen_specs = {s["id"]: s for s in cfg.get("listening", [])}
    for r in collected.get("listening", []):
        r["watch_id"] = listen_specs.get(r["id"], {}).get("watch")
    rep = {
        "watches": [{"id": w["id"], "title": w["title"], "desks": w.get("desks", []), "nav": w.get("nav", w["id"].upper()),
                     "check": w.get("check", "check the company filing"), "note": w.get("intro", ""),
                     "focus_label": w.get("focus_label", "place"), "window_days": w.get("window_days", 3),
                     "items": watch_items(ok_feeds + _extra(collected, w, now), w, now, areas=cfg.get("tech_areas"))}
                    for w in watches],
        "social": social_leads(collected.get("listening", []), watches),
        "generated": now.isoformat(timespec="seconds"),
        "tiles": [tiles[s["id"]] for s in cfg["series"] if s["id"] in tiles],
        "alerts": alerts,
        "top5": top_five(alerts, news),
        "official": [x for x in news if x["source_kind"] == "official" and x["score"] > 0],
        "vietnam": [x for x in news if x["country"] == "VN" and x["score"] > 0],
        "intl": intl_press(news),
        "hn": hn_radar(collected["hn"], cfg["tech_areas"]),
        "github": github_radar(collected["github"], cfg["tech_areas"]),
        "coverage": cov,
        "failed": [c for c in cov if c["status"] == "failed"],
        "gaps": cfg.get("known_gaps", []),
        "cost": {"ai_usd": 0.0, "note": "No AI used in this version: numbers and labels come from sources and written rules."},
        "trust_rules": {"A (data)": TRUST["A"], "A (text)": OFFICIAL, "B": TRUST["B"], "C": TRUST["C"], "D": TRUST["D"]},
    }
    rep["top5"] = event_top_picks(rep["top5"], rep["watches"], watches)
    return dedupe(rep, cfg.get("page_order", PAGE_ORDER))


_VN = re.compile(r"(?<!\w)(?:Vietnam|Viet Nam|Vietnamese|Hanoi|Ho Chi Minh City)(?!\w)", re.I)
_SG = re.compile(r"(?<!\w)(?:Singapore|Singaporean|MAS|SGX)(?!\w)")


def intl_press(news):
    """International outlets (Nikkei Asia, Reuters, Bloomberg, FT, SCMP...) on Vietnam, then Singapore. Added 2026-11-09."""
    def text(x):
        return f"{x['title']} {x.get('summary', '')}"
    foreign = [x for x in news if x["country"] not in ("VN", "SG")]
    vn = [x for x in foreign if _VN.search(text(x))]
    sg = [x for x in foreign if x not in vn and _SG.search(text(x))]
    return vn + sg


# Page order for "show each story once": a story stays in the first section that has it.
PAGE_ORDER = ["top5", "corridor", "cbam", "trade", "events", "ifc", "rules", "pol_vn", "pol_sg", "ma", "vc", "pol_world", "esg", "official", "vietnam", "intl"]


def dedupe(rep, order, cap=8):
    """Show each story once on the page. Later sections drop stories already shown and record how many
    ("dupes"), so the reader knows nothing was lost. Official and Vietnam lists are then cut to `cap`."""
    seen = {}
    watches = {w["id"]: w for w in rep["watches"]}
    for sid in order:
        holder = watches.get(sid) or (rep if sid in ("top5", "official", "vietnam", "intl") else None)
        if holder is None:
            continue
        key = "items" if sid in watches else sid
        limit = (cap if sid in ("official", "vietnam") else 12 if sid == "intl" else None)
        kept, dropped = [], {}
        for x in holder[key]:
            k = norm_title(x["title"])
            if k in seen:
                dropped[seen[k]] = dropped.get(seen[k], 0) + 1
            # Pinned sources (HCMC business dialogue: a few posts a month) are never cut by the section cap.
            elif limit is None or len(kept) < limit or x.get("pinned"):  # only stories really shown count as "shown above"
                seen[k] = sid
                kept.append(x)
        holder[key] = kept
        rep.setdefault("dupes", {})[sid] = dropped
    return rep

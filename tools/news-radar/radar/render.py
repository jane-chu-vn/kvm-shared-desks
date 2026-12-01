"""Render the report as a local HTML page (the Flash) and a vault Markdown note.

All source text is untrusted: everything is HTML-escaped and only http(s) links are kept.
Chart rules follow the dataviz guide: single-series sparklines, one hue, text in text
tokens, status shown with icon + label (never color alone), a data table for every chart.
"""
import hashlib
import json
from datetime import date, datetime, timedelta, timezone
from html import escape

from . import VERSION

SEV = {"critical": ("⛔", "Critical"), "serious": ("▲", "Serious"), "warning": ("⚠", "Warning"), "info": ("●", "Info")}


def _e(s):
    return escape(str(s if s is not None else ""), quote=True)


def _link(url, text):
    if url and str(url).startswith(("http://", "https://")):
        return f'<a href="{_e(url)}" target="_blank" rel="noopener noreferrer">{_e(text)}</a>'
    return _e(text)


def item_id(x):
    return hashlib.sha1(f"{x.get('kind')}|{x.get('id', '')}|{x['title']}".encode()).hexdigest()[:12]


def local(iso, tz_hours, fmt="%Y-%m-%d %H:%M"):
    if not iso:
        return "date unknown"
    try:
        d = datetime.fromisoformat(iso)
    except ValueError:
        return iso
    if d.tzinfo is None:
        return d.strftime("%Y-%m-%d")
    return d.astimezone(timezone(timedelta(hours=tz_hours))).strftime(fmt)


def fmt_num(v, d):
    return f"{v:,.{d}f}"


def fmt_change(tile, chg):
    if not chg:
        return "n/a"
    if tile["change_mode"] == "pct" and chg["pct"] is not None:
        arrow = "▲" if chg["pct"] > 0 else "▼" if chg["pct"] < 0 else "■"
        return f"{arrow} {chg['pct']:+.1f}%"
    arrow = "▲" if chg["abs"] > 0 else "▼" if chg["abs"] < 0 else "■"
    unit = " pp" if tile["unit"].strip() in ("%", "pp") else ""
    return f"{arrow} {chg['abs']:+.{tile['decimals']}f}{unit}"


# ---------- SVG sparkline ----------

def sparkline(tile, w=168, h=40, pad=5):
    pts = tile["spark"]
    if len(pts) < 2:
        return ""
    vals = [v for _, v in pts]
    lo, hi = min(vals), max(vals)
    span = (hi - lo) or 1
    step = (w - 2 * pad) / (len(pts) - 1)
    xy = [(pad + i * step, h - pad - (v - lo) / span * (h - 2 * pad)) for i, (_, v) in enumerate(pts)]
    poly = " ".join(f"{x:.1f},{y:.1f}" for x, y in xy)
    d = tile["decimals"]
    hits = "".join(
        f'<rect x="{x - step / 2:.1f}" y="0" width="{max(step, 2):.1f}" height="{h}" class="hit">'
        f'<title>{_e(pts[i][0])}: {fmt_num(pts[i][1], d)}{_e(tile["unit"])}</title></rect>'
        for i, (x, _) in enumerate(xy))
    lx, ly = xy[-1]
    label = (f"Trend of {tile['name']} from {pts[0][0]} to {pts[-1][0]}: "
             f"{fmt_num(pts[0][1], d)} to {fmt_num(pts[-1][1], d)}, low {fmt_num(lo, d)}, high {fmt_num(hi, d)}")
    return (f'<svg class="spark" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{_e(label)}">'
            f'<polyline points="{poly}" class="line"/>'
            f'<circle cx="{lx:.1f}" cy="{ly:.1f}" r="4" class="dot"/>{hits}</svg>')


# ---------- blocks ----------

# Kept outside f-strings: Python < 3.12 rejects backslashes inside f-string expressions.
TRUSTED_CHIP = ' <span class="chip">★ your trusted source</span>'

def refs_html(refs, tz):
    rows = []
    for i, r in enumerate(refs, 1):
        snap = f' · snapshot <code>{_e(r["snapshot"].split("/data/")[-1])}</code>' if r.get("snapshot") else ""
        data = f' · {_link(r.get("data_url"), "data file")}' if r.get("data_url") else ""
        rows.append(
            f'<li><span class="tier t{_e(r["tier"])}">{_e(r["tier"])}</span> '
            f'{_e(r.get("publisher"))}{TRUSTED_CHIP if r.get("jane") == "trusted" else ""}'
            f' · {_link(r.get("link"), r.get("title") or "source")}{data}'
            f' · published {_e(local(r.get("published"), tz, "%Y-%m-%d"))} · retrieved {_e(local(r.get("retrieved"), tz))}'
            f' · <span class="check">✔ {_e(r.get("check", ""))}</span>{snap}</li>')
    return f'<ol class="refs" aria-label="References">{"".join(rows)}</ol>'


def refs_fold(refs, tz, x):
    """Show the first source on one line; fold the full reference list and the feedback buttons."""
    r = refs[0]
    first = (f'<p class="src">Source: {_e(r.get("publisher"))}'
             f'{TRUSTED_CHIP if r.get("jane") == "trusted" else ""}'
             f' · {_link(r.get("link"), "open")}{f" · +{len(refs) - 1} more" if len(refs) > 1 else ""}</p>')
    return (f'{first}<details class="refs-box"><summary>References ({len(refs)}) and feedback</summary>'
            f'{refs_html(refs, tz)}{feedback(x)}</details>')


def more(cards, show=4, what="stories"):
    """Long lists: the first few are shown, the rest fold behind 'Show N more'."""
    if len(cards) <= show + 1:
        return "".join(cards)
    return "".join(cards[:show]) + (f'<details class="more"><summary>Show {len(cards) - show} more {what}</summary>'
                                     f'{"".join(cards[show:])}</details>')


def sec(sid, title, count, body, open_=True, note=""):
    """A collapsible section; the open or closed state is remembered in the browser."""
    badge = f'<span class="count">{_e(count)}</span>' if count != "" else ""
    return (f'<section class="sec" id="{_e(sid)}"><details data-sec="{_e(sid)}"{" open" if open_ else ""}>'
            f'<summary><h2>{_e(title)}</h2>{badge}</summary><div class="secbody">{note}{body}</div></details></section>')


def markets_html(rep, tz):
    """'Markets now' strip. The tiles are drawn by the page script from the data below, so the same code
    draws the snapshot (report time) and the live prices (every minute with ./run.sh serve)."""
    m = rep.get("markets") or {}
    if not m.get("quotes"):
        return ""
    data = json.dumps({"tz": tz, **m}, ensure_ascii=False).replace("</", "<\\/")
    groups = []
    for g in dict.fromkeys(q["group"] for q in m["quotes"]):
        groups.append(f'<h3 class="group">{_e(g)}</h3><div class="mkt" data-group="{_e(g)}"></div>')
    return (f'<div class="mkt-status" aria-live="polite"><span class="dot" aria-hidden="true"></span>'
            f'<span class="mkt-msg">Snapshot from report time</span>'
            f'<button class="tool" type="button" data-mkt="refresh">Refresh</button>'
            f'<button class="tool" type="button" data-mkt="pause" aria-pressed="false">Pause</button></div>'
            f'{"".join(groups)}<p class="muted mkt-foot">Green ▲ = up, red ▼ = down, against the previous close. Each tile shows '
            f'the time of its last price (Vietnam time); "closed" means no new price for 20 minutes. Sources: Yahoo Finance '
            f'(unofficial, tier C), SSI iBoard and VNDirect (VN-Index), PNJ (Vietnam gold, sell price; unit inferred). '
            f'Prices may be delayed by about 15 minutes. For orientation, not for trading.</p>'
            f'<script type="application/json" id="mkt-data">{data}</script>')


def trust_chip(t):
    return f'<span class="chip trust {_e(t["label"].lower())}" title="{_e(t["basis"])}">{_e(t["label"])} · tier {_e(t["tier"])}</span>'


def feedback(x):
    iid = item_id(x)
    return (f'<div class="fb"><button data-fb="useful" data-id="{iid}" data-title="{_e(x["title"])}">Useful</button>'
            f'<button data-fb="noise" data-id="{iid}" data-title="{_e(x["title"])}">Noise</button>'
            f'<span class="fb-msg" aria-live="polite"></span></div>')


def card(x, tz, n):
    if x["kind"] == "alert":
        icon, lab = SEV[x["severity"]]
        head = f'<span class="sev {x["severity"]}"><span aria-hidden="true">{icon}</span> {lab}</span>'
        body = (f'<p class="detail">{_e(x["detail"])}</p>'
                f'<p><b>Decision it touches:</b> {_e(x["decision"])}</p>'
                f'<p><b>Desks:</b> {_e(", ".join(x["desks"]))}</p>'
                f'<p><b>What would change this view:</b> {_e(x["would_change"])}</p>')
    else:
        head = f'<span class="chip">{_e(x["country"] or "Global")}</span>'
        body = (f'<p class="detail">{_e(x["summary"])}</p>' if x["summary"] else "") + \
               f'<p><b>Topics:</b> {_e(", ".join(x["topics"]))}</p>'
        if not x["trust"]["action_grade"]:
            body += '<p class="warnline">Not action-grade alone: find the primary source before acting.</p>'
    return (f'<article class="card"><div class="cardhead"><span class="num">{n}</span>{head} {trust_chip(x["trust"])}</div>'
            f'<h3>{_e(x["title"])}</h3>{body}{refs_fold(x["refs"], tz, x)}{related_fold(x)}</article>')


def related_fold(x):
    """An event's other headlines from outlets already in the references."""
    if not x.get("related"):
        return ""
    lis = "".join(f'<li>{_e(r["publisher"])} · {_link(r.get("link"), r.get("title") or "source")}</li>' for r in x["related"])
    return (f'<details class="refs-box"><summary>More headlines on this event ({len(x["related"])})</summary>'
            f'<ul class="list">{lis}</ul></details>')


def tiles_html(tiles):
    groups, order = {}, []
    for t in tiles:
        if t["group"] not in groups:
            order.append(t["group"])
        groups.setdefault(t["group"], []).append(t)
    out = []
    for g in order:
        cells = "".join(
            f'<div class="tile"><div class="tname">{_e(t["name"])}</div>'
            f'<div class="tval">{fmt_num(t["value"], t["decimals"])}<span class="unit">{_e(t["unit"])}</span></div>'
            f'<div class="tchg">{_e(fmt_change(t, t["chg_short"]))} <span class="muted">{_e(t["short_label"])}</span> · '
            f'{_e(fmt_change(t, t["chg_long"]))} <span class="muted">{_e(t["long_label"])}</span></div>'
            f'{sparkline(t)}<div class="tsrc">{_link(t["ref"]["link"], t["ref"]["publisher"])} · as of {_e(t["date"])}</div></div>'
            for t in groups[g])
        out.append(f'<h3 class="group">{_e(g)}</h3><div class="tiles">{cells}</div>')
    rows = "".join(
        f'<tr><td>{_e(t["name"])}</td><td class="r">{fmt_num(t["value"], t["decimals"])}{_e(t["unit"])}</td>'
        f'<td>{_e(t["date"])}</td><td class="r">{_e(fmt_change(t, t["chg_short"]))}</td>'
        f'<td class="r">{_e(fmt_change(t, t["chg_long"]))}</td><td>{_link(t["ref"]["link"], t["ref"]["publisher"])}</td></tr>'
        for t in tiles)
    table = (f'<details><summary>Show the numbers as a table</summary><table><thead><tr><th>Series</th><th>Latest</th>'
             f'<th>Date</th><th>Short change</th><th>Long change</th><th>Source</th></tr></thead><tbody>{rows}</tbody></table></details>')
    return "".join(out) + table


def news_list(items, tz, empty):
    if not items:
        return f'<p class="muted">{_e(empty)}</p>'
    lis = "".join(
        f'<li>{trust_chip(x["trust"])} {_link(x["refs"][0]["link"], x["title"])}'
        f'<div class="meta">{_e(x["refs"][0]["publisher"])} · {_e(local(x["refs"][0]["published"], tz))}'
        f'{" · topics: " + _e(", ".join(x["topics"])) if x["topics"] else ""}</div></li>' for x in items[:5])
    if len(items) > 6:
        rest = "".join(
            f'<li>{trust_chip(x["trust"])} {_link(x["refs"][0]["link"], x["title"])}'
            f'<div class="meta">{_e(x["refs"][0]["publisher"])} · {_e(local(x["refs"][0]["published"], tz))}</div></li>'
            for x in items[5:])
        return (f'<ul class="list">{lis}</ul><details class="more"><summary>Show {len(items) - 5} more headlines</summary>'
                f'<ul class="list">{rest}</ul></details>')
    lis += "".join(
        f'<li>{trust_chip(x["trust"])} {_link(x["refs"][0]["link"], x["title"])}'
        f'<div class="meta">{_e(x["refs"][0]["publisher"])} · {_e(local(x["refs"][0]["published"], tz))}</div></li>'
        for x in items[5:])
    return f'<ul class="list">{lis}</ul>'


def watch_html(w, tz):
    note = f'<p class="muted">{_e(w["note"])}</p>' if w.get("note") else ""
    if not w["items"]:
        return note + f'<p class="muted">No matching headlines in the last {w.get("window_days", 3)} days.</p>'
    cards = [note]
    for x in w["items"]:
        outlets = f'<span class="chip">{len(x["refs"])} outlets</span>' if len(x["refs"]) > 1 else ""
        summary = f'<p class="detail">{_e(x["summary"])}</p>' if x["summary"] else ""
        areas = f' · area: {_e(", ".join(x["areas"]))}' if x.get("areas") else ""
        if x.get("places"):
            areas += f' · {_e(w.get("focus_label", "place"))}: {_e(", ".join(x["places"]))}'
        if x.get("companies"):
            areas += f' · companies named: {_e(", ".join(x["companies"]))}'
        who = (f'<p class="meta"><b>Speakers and guests named:</b> {_e(", ".join(x["speakers"]))}</p>'
               if x.get("speakers") else "")
        if x.get("event"):
            outlets = f'<span class="chip">{_e(x["event"])}</span> {outlets}'
        if x["trust"]["action_grade"]:
            caution = ""
        elif len(x["refs"]) > 1:
            caution = ('<p class="warnline">These outlets share an owner, so they count as one source: '
                       f'{_e(w.get("check", "check the company filing"))} or an independent outlet before acting.</p>')
        else:
            caution = f'<p class="warnline">One outlet only: {_e(w.get("check", "check the company filing"))} or a second outlet before acting.</p>'
        cards.append(
            f'<article class="card"><div class="cardhead"><span class="chip">{_e(x["country"])}</span> '
            f'{trust_chip(x["trust"])} {outlets}</div><h3>{_e(x["title"])}</h3>{summary}'
            f'{who}<p class="meta">Matched: {_e(", ".join(x["matched"]))}{areas} · desks: {_e(", ".join(w["desks"]))}</p>{caution}'
            f'{refs_fold(x["refs"], tz, x)}{related_fold(x)}</article>')
    return cards[0] + more(cards[1:])


NETWORK_PARTS = [("event", "Events and webinars", "Check the date and register, or ask the association for an invitation."),
                 ("person", "People in the news", "Send a short congratulation or comment linked to the SG–VN corridor (Claude drafts, you send)."),
                 ("org", "Association updates", "Use it as an opener with the association's contact, or share it with a one-line view.")]


def network_parts(net):
    items = net.get("items", [])
    def part(key):
        return [i for i in items if (i["kind"] == "event" if key == "event" else i["kind"] != "event" and i["who_kind"] == key)]
    return [(head, tip, part(key)) for key, head, tip in NETWORK_PARTS]


def network_html(net):
    """Daily network watch: events, people and association news, with how to engage."""
    out = [f'<p class="muted">Watching {net["orgs"]} associations and {net["people"]} people (notes with '
           f'<code>watch: true</code>). Headlines are unverified until opened. Vault note: <code>{_e(net.get("note", ""))}</code></p>']
    for head, tip, items in network_parts(net):
        out.append(f'<h3 class="group">{_e(head)} ({len(items)})</h3>')
        if not items:
            out.append('<p class="muted">Nothing new.</p>')
            continue
        lis = [f'<li><b>{_e(i["name"])}</b>: {_link(i["link"], i["title"])}<div class="meta">'
               f'{"association website" if i["source"] == "website" else "news"}'
               f'{" · " + _e(i["published"][:10]) if i.get("published") else ""}</div></li>' for i in items]
        shown = "".join(lis[:6])
        rest = (f'<details class="more"><summary>Show {len(lis) - 6} more</summary><ul class="list">{"".join(lis[6:])}</ul></details>'
                if len(lis) > 6 else "")
        out.append(f'<ul class="list">{shown}</ul>{rest}<p class="meta">How to engage: {_e(tip)}</p>')
    if net.get("problems"):
        out.append(f'<p class="muted">Could not read: {_e("; ".join(net["problems"]))}</p>')
    return "".join(out)


def ec_cbam_html(c):
    """Official CBAM news from the Commission; roadmap-impact items first, with Claude's analysis status."""
    out = [f'<p class="muted">Official European Commission sources only (DG TAXUD, DG CLIMA, press releases, and the CBAM pages '
           f'compared with the last run). <b>Roadmap impact</b> = touches a CBAM roadmap milestone: Claude analyses it in '
           f'<code>cbam-sales/cbam-roadmap.md</code>. Check legal effect on EUR-Lex before client use. Vault note: '
           f'<code>{_e(c.get("note", ""))}</code></p>']
    def lis(rows):
        return "".join(
            f'<li><span class="chip">{_e(r["level"])}{" · " + _e(r["status"]) if r["status"] else ""}</span> '
            f'{_link(r["link"], r["title"])}<div class="meta">{_e(r["source"])} · '
            f'{_e((r.get("published") or "")[:10] or "new on page " + r["first_seen"][:10])}'
            f'{" · milestones: " + _e(", ".join(r["milestone_labels"])) if r["milestone_labels"] else ""}'
            f' · id ec-{_e(r["id"])}</div></li>' for r in rows)
    out.append(f'<h3 class="group">Analysis pending ({len(c["pending"])})</h3>')
    out.append(f'<ul class="list">{lis(c["pending"])}</ul>' if c["pending"] else '<p class="muted">None: every roadmap item has been analysed.</p>')
    out.append(f'<h3 class="group">New today ({len(c["today"])})</h3>')
    out.append(f'<ul class="list">{lis(c["today"])}</ul>' if c["today"] else '<p class="muted">Nothing new from the Commission today.</p>')
    rest = [r for r in c["items"] if r not in c["today"] and r not in c["pending"]][:15]
    if rest:
        out.append(f'<details class="more"><summary>Earlier EC CBAM items ({len(rest)})</summary><ul class="list">{lis(rest)}</ul></details>')
    if c.get("problems"):
        out.append(f'<p class="muted">Could not read: {_e("; ".join(c["problems"]))}</p>')
    return "".join(out)


def grants_html(g):
    """Green grants, calls and sponsorships: open calls with an eligible place first."""
    out = [f'<p class="muted">Funders of ESG and climate projects (P4G, UK PACT, Temasek Foundation, SWITCH-Asia, GEAPP, PIDG, '
           f'GGGI, Earthshot, Rockefeller, EnDev, UK FCDO, fundsforNGOs and others). <b>VN enterprise</b> = open call naming '
           f'Vietnam or a region that includes it, for companies (or a tender firms bid for); <b>VN eligible · check applicant</b> '
           f'= applicant type not stated. Eligibility, amounts and deadlines come from headlines: '
           f'confirm on the funder\'s page. Vault note: <code>{_e(g.get("note", ""))}</code></p>']
    def lis(rows):
        return "".join(
            f'<li><span class="chip">{_e(r["level"])}</span> {_link(r["link"], r["title"])}<div class="meta">{_e(r["funder"])} · '
            f'{_e((r.get("published") or "")[:10] or "new on page " + r["first_seen"][:10])}'
            f'{" · place: " + _e(", ".join(r["places"])) if r["places"] else ""}'
            f' · applicant: {_e(r.get("applicant", "not stated"))}'
            f'{" · topic: " + _e(", ".join(r["topics"])) if r["topics"] else ""}'
            f'{" · deadline (from text): " + _e(r["deadline"]) if r["deadline"] else ""}</div></li>' for r in rows)
    out.append(f'<h3 class="group">Open for Vietnamese enterprises ({len(g["apply"])})</h3>')
    out.append(f'<ul class="list">{lis(g["apply"])}</ul>' if g["apply"] else '<p class="muted">No open call for Vietnamese enterprises right now.</p>')
    rest = [r for r in g["items"] if r not in g["apply"]]
    out.append(f'<h3 class="group">Open calls elsewhere and funder news ({len(rest)})</h3>')
    out.append(more([f'<ul class="list">{lis([r])}</ul>' for r in rest], show=8, what="items") if rest else '<p class="muted">Nothing yet.</p>')
    if g.get("problems"):
        out.append(f'<p class="muted">Could not read: {_e("; ".join(g["problems"]))}</p>')
    return "".join(out)


def grant_alert_html(g):
    """Banner above Top 5: new calls a Vietnamese enterprise can apply for (shown only when there is one)."""
    if not g or not g.get("alert"):
        return ""
    lis = "".join(f'<li><b>{_e(r["level"])}</b>: {_link(r["link"], r["title"])} <span class="meta">({_e(r["funder"])}'
                  f'{"; deadline " + _e(r["deadline"]) if r["deadline"] else ""})</span></li>' for r in g["alert"])
    return (f'<section class="sec" id="grant-alert"><article class="card"><span class="sev serious"><span aria-hidden="true">▲</span> '
            f'New grant call for Vietnamese enterprises ({len(g["alert"])})</span><ul class="list">{lis}</ul>'
            f'<p class="meta">Read from headlines: confirm eligibility, co-funding and deadline on the funder\'s page. '
            f'Full list: <a href="#grants">Green grants</a>.</p></article></section>')


EVENT_PARTS = [("Attend", "High fit and coming up"), ("Consider", "Coming up, medium fit"),
               ("Follow up", "Big event that just happened: use it for outreach")]


def event_when(e):
    d = e.get("date")
    if d:
        d = date.fromisoformat(str(d))
        return {"today": "TODAY", "upcoming": d.strftime("%a %d %b %Y"), "past": "held " + d.strftime("%d %b")}[e["status"]]
    return "date to confirm" if e["status"] == "upcoming?" else "recently reported"


def event_radar_html(er):
    """Events to attend, consider or follow up, with the reasons and the next step."""
    out = [f'<p class="muted">Chosen by written rules: topics that matter to Innohype, place, who speaks, audience, your '
           f'network and coverage ({er["candidates"]} event mentions today; {er["remembered"]} events remembered across days). '
           f'<b>Dates are read from news: confirm on the organiser\'s page before you book.</b> Calendar file: '
           f'<code>data/site/events.ics</code>{" · vault note: <code>" + _e(er["note"]) + "</code>" if er.get("note") else ""}</p>']
    for dec, tip in EVENT_PARTS:
        items = [e for e in er["events"] if e["decision"] == dec]
        out.append(f'<h3 class="group">{_e(dec)} ({len(items)}) · {_e(tip)}</h3>')
        if not items:
            out.append('<p class="muted">Nothing today.</p>')
            continue
        cards = []
        for e in items:
            refs = "".join(f'<li>{_e(r["publisher"])} · {_link(r["link"], r["title"])}</li>' for r in e["refs"])
            cards.append(
                f'<article class="card"><div class="cardhead"><span class="chip">{_e(event_when(e))}</span> '
                f'<span class="chip">score {e["score"]:g}</span> <span class="chip">{e["outlets"]} outlet(s)</span></div>'
                f'<h3>{_e(e["event"] or e["title"])}</h3>'
                + (f'<p class="detail">{_e(e["title"])}</p>' if e["event"] else "")
                + f'<p class="meta"><b>Why:</b> {_e("; ".join(e["reasons"]))}</p><p><b>Next:</b> {_e(e["action"])}</p>'
                f'<details class="refs-box"><summary>Sources ({len(e["refs"])})</summary><ul class="list">{refs}</ul></details></article>')
        out.append(more(cards, show=5, what="events"))
    if er.get("problems"):
        out.append(f'<p class="muted">Could not read: {_e("; ".join(er["problems"]))}</p>')
    return "".join(out)


def social_html(rep, tz):
    if not rep["social"]:
        return '<p class="muted">No listening profiles configured.</p>'
    out = []
    for s in rep["social"]:
        status = ", ".join(f"{k}: {v}" for k, v in sorted(s["source_status"].items()))
        head = (f'<p><b>{_e(s["name"])}</b> · {_e(s["status"])}{(" (" + _e(s["error"]) + ")") if s["error"] else ""} · '
                f'kept {len(s["kept"])} of {s["total"]} posts that mention a deal</p>'
                f'<p class="meta">Platforms: {_e(status or "not run")}. A failed platform is not a quiet one.</p>')
        lis = "".join(f'<li>{trust_chip(x["trust"])} {_link(x["link"], x["title"])}'
                      f'<div class="meta">{_e(x["platform"])} · {_e(local(x.get("published"), tz, "%Y-%m-%d"))}</div></li>'
                      for x in s["kept"])
        out.append(head + (f'<ul class="list">{lis}</ul>' if lis else
                           '<p class="muted">No social post this week mentioned a deal in these markets. For M&A, the business news above is the main source.</p>'))
    return "".join(out)


def _delta(now, prev):
    if prev is None:
        return ""
    d = now - prev
    return f' <span class="muted">{"▲" if d > 0 else "▼" if d < 0 else "■"} {d:+d} vs last week</span>'


def bars(rows, unit="stories"):
    """Horizontal bars in plain HTML: one hue, bar ends rounded, value as text, hover title."""
    top = max([r["value"] for r in rows] + [1])
    out = "".join(
        f'<div class="bar-row" title="{_e(r["label"])}: {r["value"]} {unit}{_e(r.get("hint", ""))}">'
        f'<span class="bar-label">{_e(r["label"])}</span><span class="bar-track">'
        f'<span class="bar" style="width:{max(r["value"] / top * 100, 1.5 if r["value"] else 0):.1f}%"></span></span>'
        f'<span class="bar-val">{r["value"]}{r.get("extra", "")}</span></div>' for r in rows)
    return f'<div class="bars">{out}</div>'


def day_columns(days):
    top = max([d["count"] for d in days] + [1])
    cols = "".join(
        f'<div class="col{" future" if d["future"] else ""}" title="{_e(d["date"])}: '
        f'{"not yet" if d["future"] else str(d["count"]) + " stories"}"><span class="col-val">{"" if d["future"] else d["count"]}</span>'
        f'<span class="col-bar" style="height:{(d["count"] / top * 70) if not d["future"] else 10:.0f}px"></span>'
        f'<span class="col-label">{_e(d["label"])}</span></div>' for d in days)
    return f'<div class="cols" role="img" aria-label="Stories per day this week">{cols}</div>'


def _fmt_amount(kind, v):
    if kind in ("USD mn", "SGD mn"):
        cur = "US$" if kind == "USD mn" else "S$"
        return f"{cur}{v / 1000:,.1f} bn" if v >= 1000 else f"{cur}{v:,.1f} mn"
    if kind == "VND bn":
        return f"{v / 1000:,.1f} nghìn tỷ đồng" if v >= 10000 else f"{v:,.0f} tỷ đồng"
    return f"{v / 1000:,.1f} GW" if v >= 1000 else f"{v:,.0f} MW"


def digests_html(rep):
    out = []
    for d in rep.get("digests", []):
        db = d.get("dashboard") or {}
        if not db:
            continue
        geo_total = max(db["total"], 1)
        vn_share = round(100 * sum(n for g, n in db["geo"].items() if g.startswith("Việt Nam")) / geo_total)
        tiles = [("Stories this week", f'{db["total"]}{_delta(db["total"], db["prev_total"])}', f'from {len(d["sources"])} outlets'),
                 ("Covered by 2+ outlets", str(db["multi_source"]), "same story, different outlets"),
                 ("About Vietnam", f"{vn_share}%", "headline names no foreign country, or names Vietnam")]
        for kind in ("VND bn", "USD mn", "MW"):
            if kind in db["totals"]:
                n = sum(1 for a in db["amounts"] if a["kind"] == kind)
                label = "Capacity mentioned" if kind == "MW" else f"Money mentioned ({kind.split()[0]})"
                tiles.append((label, _e(_fmt_amount(kind, db["totals"][kind])), f"sum of {n} mention(s), not verified"))
        tiles_html = "".join(f'<div class="tile"><div class="tname">{_e(a)}</div><div class="tval">{b}</div>'
                             f'<div class="tsrc">{_e(c)}</div></div>' for a, b, c in tiles)
        cat_rows = [{"label": f'{c["emoji"]} {c["name"]}', "value": c["count"],
                     "extra": _delta(c["count"], c["prev"]) if c["prev"] is not None else ""} for c in db["categories"]]
        geo_rows = [{"label": g, "value": n} for g, n in sorted(db["geo"].items(), key=lambda kv: -kv[1])]
        groups = []
        for c in db["categories"]:
            items = [x for x in db["stories"] if x["category"] == c["name"]]
            if not items:
                continue
            lis = "".join(
                f'<li><span aria-hidden="true">{_e(x["emoji"])}</span> {_link(x["link"], x["title"])}'
                f'<div class="meta">{_e(x["lead"])}</div><div class="chips"><span class="chip">{_e(x["geo"])}</span>'
                f'<span class="chip">{_e(", ".join(x["sources"]))}</span>'
                + "".join(f'<span class="chip amount">{_e(a["text"])}</span>' for a in x["amounts"]) + "</div></li>"
                for x in items)
            groups.append(f'<div class="area"><h4>{_e(c["emoji"])} {_e(c["name"])} ({len(items)})</h4><ul class="list">{lis}</ul></div>')
        amt_rows = "".join(f'<tr><td>{_link(a["link"], a["title"])}</td><td class="r">{_e(a["text"])}</td>'
                           f'<td>{_e(a["kind"])}</td><td>{_e(", ".join(a["sources"]))}</td></tr>' for a in db["amounts"])
        amt_html = (f'<div class="scroll"><table><thead><tr><th>Story</th><th>As written</th><th>Unit</th><th>Sources</th></tr></thead>'
                    f'<tbody>{amt_rows}</tbody></table></div><p class="muted">Amounts are copied from headlines and leads. '
                    'A company\'s size, a plan and a signed deal look the same in text, so read the story before using a number. '
                    'VND and USD are not converted.</p>') if amt_rows else '<p class="muted">No amounts mentioned this week.</p>'
        out.append(sec(
            f'digest-{d["id"]}', f'Net Zero dashboard, week {d["week"]}/{d["year"]}', db["total"],
            f'<p class="muted">{db["total"]} stories collected since Monday ({d["collected"]} articles before merging duplicates). '
            'Run the report every day so no story is missed. Categories and amounts are tagged by rules; lead lines are the publishers\' own text.</p>'
            f'<div class="tiles">{tiles_html}</div>'
            f'<div class="dash2"><div class="panel"><h3 class="group">By category</h3>{bars(cat_rows)}</div>'
            f'<div class="panel"><h3 class="group">By day</h3>{day_columns(db["days"])}'
            f'<h3 class="group">Where</h3>{bars(geo_rows)}</div></div>'
            f'<h3 class="group">Stories by category</h3><div class="areas">{"".join(groups)}</div>'
            f'<h3 class="group">Amounts mentioned</h3>{amt_html}'
            f'<details><summary>Text to share (same as the vault note)</summary>'
            f'<button class="toggle copy" type="button" data-copy="digest-{_e(d["id"])}-text">Copy text</button> '
            f'<span class="fb-msg" aria-live="polite"></span>'
            f'<pre class="digest" id="digest-{_e(d["id"])}-text">{_e(d["text"])}</pre></details>', open_=False))
    return "".join(out)


def glance_html(rep):
    sev = [a["severity"] for a in rep["alerts"]]
    worst = next((SEV[k][1] for k in ("critical", "serious", "warning") if k in sev), "None")
    ok = sum(1 for c in rep["coverage"] if c["status"] == "ok")
    cells = [("Alerts", str(len(rep["alerts"])), f"highest: {worst}", "#top5")]
    for w in rep.get("watches", []):
        strong = sum(1 for x in w["items"] if x["trust"]["action_grade"])
        cells.append((w["title"].split(":")[0], str(len(w["items"])), f"{strong} action-grade", f'#watch-{w["id"]}'))
    for d in rep.get("digests", []):
        db = d.get("dashboard") or {}
        cells.append((f'Net Zero, week {d["week"]}', str(db.get("total", 0)), "stories so far", f'#digest-{d["id"]}'))
    cells.append(("Sources working", f"{ok}/{len(rep['coverage'])}", f"{len(rep['failed'])} failed", "#coverage"))
    return '<div class="tiles glance">' + "".join(
        f'<a class="tile" href="{h}"><div class="tname">{_e(a)}</div><div class="tval">{_e(b)}</div><div class="tsrc">{_e(c)}</div></a>'
        for a, b, c, h in cells) + "</div>"


def tech_html(rep, tz):
    hn = rep["hn"]
    blocks = []
    for area, items in hn.items():
        lis = "".join(f'<li>{_link(i["link"] or i["discussion"], i["title"])} '
                      f'<span class="meta">{i["points"]} points · {_link(i["discussion"], str(i["comments"]) + " comments")}</span></li>'
                      for i in items) or '<li class="muted">Nothing on the front pages for this area.</li>'
        blocks.append(f'<div class="area"><h4>{_e(area)}</h4><ul class="list">{lis}</ul></div>')
    hn_html = f'<div class="areas">{"".join(blocks)}</div>' if blocks else '<p class="muted">Hacker News not available today.</p>'
    rows = "".join(
        f'<tr><td>{_link(r["link"], r["title"])}<div class="meta">{_e(r["summary"])}</div></td>'
        f'<td class="r">{r["stars"]:,}</td><td class="r">{r["forks"]:,}</td><td class="r">{_e(r["age_days"])}</td>'
        f'<td>{_e(", ".join(r["areas"]) or "-")}</td>'
        f'<td>{"".join(f"<div class=flag><span aria-hidden=true>⚠</span> {_e(f)}</div>" for f in r["flags"]) or "<span class=muted>none</span>"}</td></tr>'
        for r in rep["github"])
    gh_html = (f'<div class="scroll"><table><thead><tr><th>New repository (last 7 days)</th><th>Stars</th><th>Forks</th>'
               f'<th>Age (days)</th><th>Area</th><th>Checks</th></tr></thead><tbody>{rows}</tbody></table></div>'
               '<p class="muted">Stars and forks show popularity, not quality or safety. Never install code from this list without a review.</p>'
               if rows else '<p class="muted">GitHub not available today.</p>')
    return f'<h3 class="group">Hacker News front page, by technology area</h3>{hn_html}<h3 class="group">GitHub: new and rising</h3>{gh_html}'


def coverage_html(rep):
    ok = sum(1 for c in rep["coverage"] if c["status"] == "ok")
    rows = "".join(
        f'<tr class="{c["status"]}"><td>{_e(c["name"])}</td><td>{_e(c["tier"])}</td>'
        f'<td><span aria-hidden="true">{"✔" if c["status"] == "ok" else "✖" if c["status"] == "failed" else "○"}</span> {_e(c["status"])}</td>'
        f'<td class="r">{c["count"]}</td><td class="meta">{_e(c["error"])}</td></tr>' for c in rep["coverage"])
    gaps = "".join(f"<li>{_e(g)}</li>" for g in rep["gaps"])
    rules = "".join(f'<li><b>Tier {k}: {_e(v[0])}</b> = {_e(v[1])}</li>' for k, v in rep["trust_rules"].items())
    return (f'<p>{ok} of {len(rep["coverage"])} sources worked. A failed source is not a quiet source.</p>'
            f'<div class="scroll"><table><thead><tr><th>Source</th><th>Tier</th><th>Status</th><th>Items</th><th>Error</th></tr></thead>'
            f'<tbody>{rows}</tbody></table></div><h3 class="group">Not covered yet</h3><ul class="list">{gaps}</ul>'
            f'<h3 class="group">What the labels mean</h3><ul class="list">{rules}</ul>')


CSS = """
:root{color-scheme:light;--bg:#f4f3ef;--surface-1:#fcfcfb;--line:#e2e0d9;--text-primary:#0b0b0b;--text-secondary:#52514e;
--series-1:#2a78d6;--good:#0ca30c;--warning:#fab219;--serious:#ec835a;--critical:#d03b3b;--link:#1b5fb3}
@media (prefers-color-scheme:dark){:root:where(:not([data-theme="light"])){color-scheme:dark;--bg:#111110;--surface-1:#1a1a19;
--line:#2f2f2c;--text-primary:#f0efec;--text-secondary:#c3c2b7;--series-1:#3987e5;--link:#7fb2f0}}
:root[data-theme="dark"]{color-scheme:dark;--bg:#111110;--surface-1:#1a1a19;--line:#2f2f2c;--text-primary:#f0efec;
--text-secondary:#c3c2b7;--series-1:#3987e5;--link:#7fb2f0}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text-primary);
font:15px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}
main{max-width:1080px;margin:0 auto;padding:16px}a{color:var(--link)}
header.top{display:flex;flex-wrap:wrap;gap:8px 16px;align-items:baseline;justify-content:space-between;margin:8px 0 16px}
h1{font-size:22px;margin:0}h2{font-size:18px;margin:28px 0 10px;padding-top:10px;border-top:1px solid var(--line)}
h3{font-size:16px;margin:6px 0}h3.group{font-size:13px;text-transform:uppercase;letter-spacing:.04em;color:var(--text-secondary);margin:16px 0 8px}
h4{font-size:13px;margin:12px 0 4px;color:var(--text-secondary)}
.muted,.meta{color:var(--text-secondary)}.meta{font-size:13px}
nav.toc{display:flex;flex-wrap:wrap;gap:6px 14px;font-size:14px}
.card{background:var(--surface-1);border:1px solid var(--line);border-radius:10px;padding:14px 16px;margin:0 0 12px}
.cardhead{display:flex;flex-wrap:wrap;gap:8px;align-items:center}.num{font-weight:700;color:var(--text-secondary)}
.card p{margin:6px 0}.detail{font-size:16px}.warnline{color:var(--text-secondary);font-style:italic}
.chip{display:inline-block;border:1px solid var(--line);border-radius:999px;padding:1px 9px;font-size:12px;color:var(--text-secondary)}
.chip.trust.confirmed,.chip.trust.official{border-color:var(--good)}.chip.trust.plausible{border-color:var(--warning)}.chip.trust.unverified{border-color:var(--serious)}
.sev{font-weight:700;font-size:13px;padding:1px 9px;border-radius:999px;border:2px solid}
.sev.critical{border-color:var(--critical)}.sev.serious{border-color:var(--serious)}.sev.warning{border-color:var(--warning)}.sev.good{border-color:var(--good)}
ol.refs{font-size:13px;margin:4px 0 8px;padding-left:22px;color:var(--text-secondary)}ol.refs li{margin:3px 0}
.tier{display:inline-block;min-width:18px;text-align:center;font-weight:700;border:1px solid var(--line);border-radius:4px;font-size:11px}
.check{color:var(--text-secondary)}code{font-size:12px}
.fb{display:flex;gap:8px;align-items:center;margin-top:6px}.fb button{font:inherit;font-size:13px;padding:3px 12px;border-radius:6px;
border:1px solid var(--line);background:transparent;color:var(--text-primary);cursor:pointer;min-height:32px}.fb-msg{font-size:13px;color:var(--text-secondary)}
.tiles{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:10px}
.tile{background:var(--surface-1);border:1px solid var(--line);border-radius:10px;padding:10px 12px}
.tname{font-size:13px;color:var(--text-secondary)}.tval{font-size:24px;font-weight:650;font-variant-numeric:tabular-nums}
.unit{font-size:14px;font-weight:400;color:var(--text-secondary);margin-left:2px}.tchg{font-size:12px;font-variant-numeric:tabular-nums}
.tsrc{font-size:12px;color:var(--text-secondary)}
.spark{display:block;margin:6px 0 2px;max-width:100%;height:auto}.spark .line{fill:none;stroke:var(--series-1);stroke-width:2;stroke-linejoin:round}
.spark .dot{fill:var(--series-1);stroke:var(--surface-1);stroke-width:2}.spark .hit{fill:transparent}.spark .hit:hover{fill:var(--line);opacity:.6}
table{border-collapse:collapse;width:100%;font-size:13px;background:var(--surface-1)}th,td{border-bottom:1px solid var(--line);padding:6px 8px;text-align:left;vertical-align:top}
td.r,th.r{text-align:right;font-variant-numeric:tabular-nums}.scroll{overflow-x:auto}tr.failed td{color:var(--text-primary)}
details{margin:10px 0}summary{cursor:pointer;color:var(--link)}
ul.list{padding-left:18px;margin:6px 0}ul.list li{margin:6px 0}
.areas{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:10px}.area{background:var(--surface-1);border:1px solid var(--line);border-radius:10px;padding:8px 12px}
.flag{font-size:12px}.toggle{font:inherit;font-size:13px;border:1px solid var(--line);background:transparent;color:var(--text-primary);border-radius:6px;padding:3px 10px;min-height:32px}
.glance{margin:8px 0 4px}.glance a.tile{text-decoration:none;color:inherit}.glance a.tile:hover{border-color:var(--series-1)}
.dash2{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:12px;margin-top:10px}
.panel{background:var(--surface-1);border:1px solid var(--line);border-radius:10px;padding:8px 14px 12px}
.bars{display:grid;gap:6px}.bar-row{display:grid;grid-template-columns:minmax(140px,50%) 1fr auto;gap:8px;align-items:center;font-size:13px}
.bar-label{line-height:1.3}.bar-track{height:12px;display:block}
.bar{display:block;height:12px;background:var(--series-1);border-radius:0 4px 4px 0}.bar-val{font-variant-numeric:tabular-nums;white-space:nowrap}
.cols{display:flex;gap:8px;align-items:flex-end;height:118px;padding-top:4px}.col{flex:1;display:flex;flex-direction:column;align-items:center;justify-content:flex-end;gap:3px;font-size:12px}
.col-bar{width:70%;max-width:34px;min-height:2px;background:var(--series-1);border-radius:4px 4px 0 0;display:block}
.col.future .col-bar{background:transparent;border:1px dashed var(--line);border-bottom:none}.col-label{color:var(--text-secondary)}
.chips{display:flex;flex-wrap:wrap;gap:4px;margin-top:3px}.chip.amount{border-style:dashed}
pre.digest{white-space:pre-wrap;background:var(--surface-1);border:1px solid var(--line);border-radius:10px;padding:12px 14px;font:14px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}
footer{margin:28px 0 8px;font-size:12px;color:var(--text-secondary)}
nav.menu{position:sticky;top:0;z-index:5;background:var(--bg);border-bottom:1px solid var(--line);margin:0 -16px;padding:8px 16px;
display:flex;flex-wrap:wrap;gap:8px 12px;align-items:center;justify-content:space-between}
.navlinks{display:flex;flex-wrap:wrap;gap:4px 16px;font-size:14px;min-width:0;flex:1 1 600px;line-height:1.9}
.ngroup{display:inline-flex;flex-wrap:wrap;gap:2px 2px;align-items:center}
.nlabel{white-space:nowrap;font-size:11px;text-transform:uppercase;letter-spacing:.04em;color:var(--text-secondary);margin-right:4px}
nav.menu a{white-space:nowrap;text-decoration:none;padding:3px 9px;border-radius:999px;color:var(--link)}
nav.menu a b{font-weight:600;font-size:12px;color:var(--text-secondary)}
nav.menu a:hover{background:var(--surface-1)}nav.menu a.active{background:var(--series-1);color:#fff}nav.menu a.active b{color:#fff}
.navtools{display:flex;gap:6px;flex-shrink:0}.tool{font:inherit;font-size:12px;border:1px solid var(--line);background:var(--surface-1);
color:var(--text-primary);border-radius:6px;padding:3px 9px;min-height:30px;cursor:pointer}
section.sec{scroll-margin-top:calc(var(--navh,60px) + 8px);border-top:1px solid var(--line);margin-top:14px}
section.sec>details{margin:0}
section.sec>details>summary{list-style:none;display:flex;align-items:center;gap:10px;padding:12px 0 8px;color:var(--text-primary)}
section.sec>details>summary::-webkit-details-marker{display:none}
section.sec>details>summary::before{content:"▸";color:var(--text-secondary);font-size:14px;transition:transform .15s}
section.sec>details[open]>summary::before{transform:rotate(90deg)}
section.sec h2{display:inline;margin:0;padding:0;border:0;font-size:18px}
.count{font-size:12px;font-weight:600;border:1px solid var(--line);border-radius:999px;padding:0 8px;color:var(--text-secondary);font-variant-numeric:tabular-nums}
.secbody{padding-bottom:6px}
p.src{font-size:13px;color:var(--text-secondary)}.refs-box{margin:4px 0 0}.refs-box>summary{font-size:13px}
details.more>summary{margin:2px 0 12px;font-size:14px}
.totop{position:fixed;right:16px;bottom:16px;z-index:6;background:var(--surface-1);border:1px solid var(--line);border-radius:999px;
padding:8px 14px;text-decoration:none;font-size:14px;box-shadow:0 2px 8px rgba(0,0,0,.12);opacity:0;pointer-events:none;transition:opacity .2s}
.totop.show{opacity:1;pointer-events:auto}
.mkt-status{display:flex;flex-wrap:wrap;align-items:center;gap:8px;font-size:13px;color:var(--text-secondary);margin:0 0 4px}
.mkt-status .dot{width:9px;height:9px;border-radius:50%;background:var(--line)}.mkt-status.live .dot{background:var(--good);box-shadow:0 0 0 3px rgba(12,163,12,.18)}
.mkt-status.stale .dot{background:var(--warning)}
.mkt{display:grid;grid-template-columns:repeat(auto-fill,minmax(165px,1fr));gap:8px}
.q{display:block;text-decoration:none;color:inherit;background:var(--surface-1);border:1px solid var(--line);border-radius:10px;padding:8px 10px;min-width:0}
.q:hover{border-color:var(--series-1)}.q:focus-visible{outline:2px solid var(--series-1);outline-offset:2px}
.q .qn{font-size:12px;color:var(--text-secondary);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.q .qv{font-size:20px;font-weight:650;font-variant-numeric:tabular-nums;line-height:1.25}.q .qv small{font-size:12px;font-weight:400;color:var(--text-secondary)}
.q .qc{font-size:13px;font-weight:600;font-variant-numeric:tabular-nums}.q .up{color:var(--good)}.q .down{color:var(--critical)}.q .flat{color:var(--text-secondary)}
.q .qt{font-size:11px;color:var(--text-secondary);display:flex;justify-content:space-between;gap:6px}
.q .closed{border:1px solid var(--line);border-radius:999px;padding:0 6px}
.q svg{display:block;width:100%;height:30px;margin:3px 0 1px}.q svg path{fill:none;stroke:var(--series-1);stroke-width:1.6}
.q svg path.up{stroke:var(--good)}.q svg path.down{stroke:var(--critical)}.q svg line{stroke:var(--line);stroke-dasharray:3 3}
.q.failed .qv{font-size:14px;color:var(--text-secondary)}.q.flash{animation:fl 1s}@keyframes fl{from{background:var(--line)}}
.mkt-foot{font-size:12px}
@media (max-width:600px){.tval{font-size:20px}h1{font-size:19px}.mkt{grid-template-columns:repeat(2,minmax(0,1fr))}
.navlinks{flex-wrap:nowrap;overflow-x:auto;scrollbar-width:none;-webkit-overflow-scrolling:touch}.ngroup{flex-wrap:nowrap}
.navtools{display:none}nav.menu{padding:6px 16px}}
"""

JS = """
document.querySelectorAll('[data-fb]').forEach(b=>b.addEventListener('click',async()=>{
 const msg=b.parentElement.querySelector('.fb-msg');
 if(location.protocol==='file:'){msg.textContent='To save feedback, open the page with ./run.sh serve';return;}
 try{const r=await fetch('/feedback',{method:'POST',headers:{'Content-Type':'application/json'},
   body:JSON.stringify({id:b.dataset.id,vote:b.dataset.fb,title:b.dataset.title})});
   msg.textContent=r.ok?'Saved: '+b.dataset.fb:'Could not save';}catch(e){msg.textContent='Could not save';}
}));
document.querySelectorAll('[data-copy]').forEach(b=>b.addEventListener('click',async()=>{
 const msg=b.nextElementSibling;try{await navigator.clipboard.writeText(document.getElementById(b.dataset.copy).textContent);
 msg.textContent='Copied';}catch(e){msg.textContent='Select the text and copy it by hand';}}));
const t=document.querySelector('.toggle:not(.copy)');let theme=null;
try{theme=localStorage.getItem('radar-theme')}catch(e){}
if(theme)document.documentElement.dataset.theme=theme;
// Markets now: draw tiles from data; refresh every minute when served by ./run.sh serve.
(function(){
 const el=document.getElementById('mkt-data');if(!el)return;
 let data=JSON.parse(el.textContent);const tz=data.tz||7;
 const status=document.querySelector('.mkt-status'),msg=status.querySelector('.mkt-msg');
 const fmt=(v,d)=>v==null?'–':Number(v).toLocaleString('en-US',{minimumFractionDigits:d,maximumFractionDigits:d});
 const vt=iso=>{if(!iso)return'';const d=new Date(Date.parse(iso)+tz*3600e3);return d.toISOString().slice(11,16)};
 const spark=(pts,prev,cls)=>{if(!pts||pts.length<2)return'';const all=prev!=null?pts.concat([prev]):pts;
  const lo=Math.min(...all),hi=Math.max(...all),r=hi-lo||1,w=100,h=30,X=i=>(i/(pts.length-1)*w).toFixed(1),Y=v=>(h-2-(v-lo)/r*(h-4)).toFixed(1);
  const base=prev!=null?`<line x1="0" x2="${w}" y1="${Y(prev)}" y2="${Y(prev)}"/>`:'';
  return `<svg viewBox="0 0 ${w} ${h}" preserveAspectRatio="none" aria-hidden="true">${base}<path class="${cls}" d="M${pts.map((v,i)=>X(i)+' '+Y(v)).join(' L')}"/></svg>`};
 const esc=t=>String(t==null?'':t).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
 const old={};
 function draw(d){
  document.querySelectorAll('.mkt').forEach(g=>g.innerHTML='');
  d.quotes.forEach(q=>{const g=document.querySelector(`.mkt[data-group="${CSS.escape(q.group)}"]`);if(!g)return;
   const t=document.createElement('a');t.className='q';t.href=q.link||'#';t.target='_blank';t.rel='noopener';
   if(q.status!=='ok'){t.classList.add('failed');t.innerHTML=`<div class="qn">${esc(q.short)}</div><div class="qv">not available</div><div class="qt">${esc(q.error)}</div>`;g.appendChild(t);return;}
   const cls=q.change==null?'flat':q.change>0?'up':q.change<0?'down':'flat',ar={up:'▲',down:'▼',flat:'■'}[cls];
   const chg=q.change==null?(q.buy!=null?'buy '+fmt(q.buy,q.decimals):'no previous close'):`${ar} ${q.change>0?'+':''}${fmt(q.change,q.decimals)} (${q.pct>0?'+':''}${fmt(q.pct,2)}%)`;
   const age=q.at?(Date.now()-Date.parse(q.at))/60000:999,closed=age>20;
   t.title=`${q.name} · ${q.source}${q.note?' · '+q.note:''} · open the source`;
   t.innerHTML=`<div class="qn">${esc(q.short)}</div><div class="qv">${fmt(q.value,q.decimals)}<small>${esc(q.unit)}</small></div>`+
    `<div class="qc ${cls}">${esc(chg)}</div>${spark(q.spark,q.prev,cls)}`+
    `<div class="qt"><span>${q.at?'as of '+vt(q.at)+' VN':''}</span>${closed&&q.at?'<span class="closed">closed</span>':''}</div>`;
   if(old[q.id]!=null&&old[q.id]!==q.value)t.classList.add('flash');old[q.id]=q.value;g.appendChild(t);});
 }
 draw(data);
 const served=location.protocol.startsWith('http');let paused=false,timer=null;
 const say=(cls,text)=>{status.className='mkt-status '+cls;msg.textContent=text};
 if(!served){say('','Snapshot from report time ('+vt(data.fetched)+'). For live prices every minute, open the page with ./run.sh serve');
  status.querySelectorAll('button').forEach(b=>b.hidden=true);return;}
 async function load(){try{const r=await fetch('/quotes',{cache:'no-store'});if(!r.ok)throw 0;data={tz,...await r.json()};draw(data);
   say('live','Live · updated '+vt(data.fetched)+' · refreshes every minute')}catch(e){say('stale','Could not refresh; showing the last prices ('+vt(data.fetched)+')')}}
 const start=()=>{clearInterval(timer);timer=setInterval(()=>{if(!paused&&!document.hidden)load()},60000)};
 status.querySelector('[data-mkt=refresh]').addEventListener('click',load);
 const pb=status.querySelector('[data-mkt=pause]');pb.addEventListener('click',()=>{paused=!paused;pb.textContent=paused?'Resume':'Pause';
  pb.setAttribute('aria-pressed',paused);if(paused)say('stale','Paused · last update '+vt(data.fetched))});
 document.addEventListener('visibilitychange',()=>{if(!document.hidden&&!paused)load()});
 load();start();
})();
// Sections: remember open or closed, fold or open all, open a section when its menu link is used.
const secs=[...document.querySelectorAll('details[data-sec]')];let saved={};
try{saved=JSON.parse(localStorage.getItem('radar-secs')||'{}')}catch(e){}
secs.forEach(d=>{if(d.dataset.sec in saved)d.open=saved[d.dataset.sec];
 d.addEventListener('toggle',()=>{saved[d.dataset.sec]=d.open;try{localStorage.setItem('radar-secs',JSON.stringify(saved))}catch(e){}});});
document.querySelectorAll('[data-all]').forEach(b=>b.addEventListener('click',()=>secs.forEach(d=>d.open=b.dataset.all==='open')));
function openTo(id){const el=document.getElementById(id);const d=el&&el.querySelector('details[data-sec]');if(d)d.open=true;}
document.querySelectorAll('a[href^="#"]').forEach(a=>a.addEventListener('click',()=>openTo(a.getAttribute('href').slice(1))));
if(location.hash)openTo(location.hash.slice(1));
const bar=document.querySelector('nav.menu');const setH=()=>document.documentElement.style.setProperty('--navh',bar.offsetHeight+'px');
setH();addEventListener('resize',setH);
const links=new Map([...document.querySelectorAll('nav.menu a')].map(a=>[a.getAttribute('href').slice(1),a]));
if('IntersectionObserver' in window){const io=new IntersectionObserver(es=>es.forEach(e=>{const a=links.get(e.target.id);
 if(a&&e.isIntersecting){links.forEach(x=>x.classList.remove('active'));a.classList.add('active');
 a.scrollIntoView({block:'nearest',inline:'nearest'});}}),{rootMargin:'-20% 0px -70% 0px'});
 document.querySelectorAll('section.sec').forEach(s=>io.observe(s));}
const toTop=document.querySelector('.totop');addEventListener('scroll',()=>toTop.classList.toggle('show',scrollY>600),{passive:true});
t&&t.addEventListener('click',()=>{const cur=document.documentElement.dataset.theme||
 (matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light');const nx=cur==='dark'?'light':'dark';
 document.documentElement.dataset.theme=nx;try{localStorage.setItem('radar-theme',nx)}catch(e){}});
"""


# Vietnam and Singapore are Innohype's home markets (the first bricks), so they come first.
NAV_GROUPS = [("Home: VN & SG", ("corridor", "cbam", "trade", "events", "ifc", "rules", "pol_vn", "pol_sg")), ("Deals", ("ma", "vc")), ("World", ("pol_world",)),
              ("Sustainability", ("esg",)), ("Digital assets", ("crypto",))]
NAMES = {"top5": "Top 5", "corridor": "Corridor", "ma": "M&A", "vc": "VC & PE", "pol_vn": "Politics VN", "pol_world": "Politics world",
         "esg": "ESG", "official": "Official", "rules": "Rules VN·SG", "pol_sg": "Politics SG", "crypto": "Crypto",
         "cbam": "CBAM & exporters", "trade": "Tax & Customs XNK", "events": "Events", "ifc": "Financial centres",
         "vietnam": "Vietnam", "intl": "VN·SG intl press"}


def dupes_note(rep, sid):
    """Tell the reader when stories were left out because an earlier section already shows them."""
    d = (rep.get("dupes") or {}).get(sid) or {}
    if not d:
        return ""
    n = sum(d.values())
    where = ", ".join(NAMES.get(k, k) for k in d)
    return f'<p class="muted dup">{n} more {"story is" if n == 1 else "stories are"} already shown above ({_e(where)}).</p>'


def render_html(rep, tz=7):
    day = local(rep["generated"], tz, "%A %d %B %Y")
    ok = sum(1 for c in rep["coverage"] if c["status"] == "ok")
    if rep["top5"]:
        top = "".join(card(x, tz, i) for i, x in enumerate(rep["top5"], 1))
    else:
        top = ('<article class="card"><span class="sev good"><span aria-hidden="true">✔</span> Quiet day</span>'
               '<p class="detail">Nothing crossed your thresholds and no high-priority headline was found.</p></article>')
    failed = (f' · <b>{len(rep["failed"])} failed</b>' if rep["failed"] else "")
    watches = {w["id"]: w for w in rep.get("watches", [])}
    hn_n = sum(len(v) for v in rep["hn"].values()) if isinstance(rep.get("hn"), dict) else ""
    social_n = sum(len(x["kept"]) for x in rep["social"])
    digests = rep.get("digests", [])

    # Sticky menu: groups of links, each with its count; the section on screen is highlighted.
    def link(sid, label, n):
        return f'<a href="#{_e(sid)}">{_e(label)}{f" <b>{_e(n)}</b>" if n != "" else ""}</a>'
    groups = [("Decide", ([link("live", "Markets now", "")] if (rep.get("markets") or {}).get("quotes") else [])
               + [link("top5", "Top 5", len(rep["top5"]))])]
    ec = rep.get("ec_cbam")
    if ec:
        groups[0][1].append(link("ec-cbam", "EC CBAM", len(ec["pending"]) + len(ec["today"])))
    gr = rep.get("grants")
    if gr:
        groups[0][1].append(link("grants", "Green grants (VN)", len(gr["apply"])))
    er = rep.get("event_radar")
    if er:
        groups[0][1].append(link("events-radar", "Events to attend", er["counts"]["Attend"]))
    net = rep.get("network")
    if net:
        groups.append(("Network", [link("network", "Events & people", len(net["items"]))]))
    placed = set()
    for name, ids in NAV_GROUPS:
        links = [link(f"watch-{i}", watches[i].get("nav", i.upper()), len(watches[i]["items"])) for i in ids if i in watches]
        placed |= set(ids)
        if name == "Sustainability":
            links += [link(f"digest-{d['id']}", "Net Zero (weekly)", (d.get("dashboard") or {}).get("total", ""))
                      for d in digests if d.get("dashboard")]
        if links:
            groups.append((name, links))
    other = [link(f"watch-{w['id']}", w.get("nav", w["id"].upper()), len(w["items"])) for w in rep.get("watches", []) if w["id"] not in placed]
    if other:
        groups.append(("Watches", other))
    groups.append(("Markets", [link("macro", "Macro", len(rep["tiles"])), link("official", "Official", len(rep["official"])),
                               link("vietnam", "Vietnam", len(rep["vietnam"])),
                               link("intl", "VN·SG intl press", len(rep.get("intl", [])))]))
    groups.append(("Radar", [link("social", "Social", social_n), link("tech", "Tech", hn_n),
                             link("coverage", "Sources", f"{ok}/{len(rep['coverage'])}")]))
    nav = "".join(f'<span class="ngroup"><span class="nlabel">{_e(g)}</span>{"".join(ls)}</span>' for g, ls in groups)

    order = [w for ids in [x for _, x in NAV_GROUPS] for i in ids if (w := watches.get(i))]
    order += [w for w in rep.get("watches", []) if w not in order]
    watch_secs = "".join(sec(f"watch-{w['id']}", w["title"], len(w["items"]), watch_html(w, tz), note=dupes_note(rep, w["id"]))
                         + (digests_html(rep) if w["id"] == "esg" else "") for w in order)
    if "esg" not in watches:
        watch_secs += digests_html(rep)
    vn_note = '<p class="muted">Headlines stay in Vietnamese; topics are tagged in English.</p>'
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>News Radar Flash</title>
<style>{CSS}</style></head><body><main id="top">
<header class="top"><div><h1>News Radar · Morning Flash</h1><div class="muted">{_e(day)} · generated {_e(local(rep["generated"], tz))} (UTC+{tz})</div></div>
<div class="muted">{ok}/{len(rep["coverage"])} sources ok{failed} · AI cost today ${rep["cost"]["ai_usd"]:.2f} <button class="toggle" type="button">Light/dark</button></div></header>
<nav class="menu" aria-label="Sections"><div class="navlinks">{nav}</div>
<div class="navtools"><button class="tool" type="button" data-all="close">Fold all</button><button class="tool" type="button" data-all="open">Open all</button></div></nav>
{sec("live", "Markets now: indexes, gold and oil", len((rep.get("markets") or {}).get("quotes", [])), markets_html(rep, tz)) if (rep.get("markets") or {}).get("quotes") else ""}
{grant_alert_html(rep.get("grants"))}
{sec("top5", "Top 5: what may change a decision", len(rep["top5"]), top)}
{sec("ec-cbam", "EC CBAM: official Commission news and roadmap impact", len(ec["pending"]) + len(ec["today"]), ec_cbam_html(ec)) if ec else ""}
{sec("grants", "Green grants & calls: funding and sponsorships for ESG projects", len(gr["items"]), grants_html(gr)) if gr else ""}
{sec("events-radar", "Event radar: attend, consider, follow up", len(er["events"]), event_radar_html(er)) if er else ""}
{sec("network", "Network watch: events, webinars and news of your associations and people", len(net["items"]), network_html(net)) if net else ""}
{watch_secs}
{sec("macro", "Macro strip", len(rep["tiles"]), tiles_html(rep["tiles"]))}
{sec("official", "Official announcements (tier A)", len(rep["official"]), news_list(rep["official"], tz, "No other official announcements in the window."), note=dupes_note(rep, "official"))}
{sec("vietnam", "Vietnam watch", len(rep["vietnam"]), news_list(rep["vietnam"], tz, "No other Vietnam headlines."), note=vn_note + dupes_note(rep, "vietnam"))}
{sec("intl", "Vietnam & Singapore in the international press (Nikkei Asia, Reuters, Bloomberg, FT, SCMP...)", len(rep.get("intl", [])), news_list(rep.get("intl", []), tz, "No other international stories on Vietnam or Singapore."), note=dupes_note(rep, "intl")) if "intl" in rep else ""}
{sec("social", "Social listening (leads only, tier D)", social_n, social_html(rep, tz), open_=False)}
{sec("tech", "Tech radar (leads only, tier D)", hn_n, tech_html(rep, tz), open_=False)}
{sec("coverage", "Coverage, gaps and label rules", f"{ok}/{len(rep['coverage'])}", coverage_html(rep), open_=False)}
<footer>News Radar v{VERSION} · local only · {_e(rep["cost"]["note"])} · Not investment or legal advice: you decide.</footer>
</main><a class="totop" href="#top" aria-label="Back to top">↑ Top</a><script>{JS}</script></body></html>"""


def render_markdown(rep, html_path, tz=7):
    day = local(rep["generated"], tz, "%Y-%m-%d")
    lines = ["---", "type: raw", "PARA: Projects", "status: active", "tags: [news-radar, daily-report]",
             f"created: {day}", f"updated: {day}", "---", "", f"# News Radar Flash {day}", "",
             f"Full page: `{html_path}` · AI cost ${rep['cost']['ai_usd']:.2f} · "
             f"{sum(1 for c in rep['coverage'] if c['status'] == 'ok')}/{len(rep['coverage'])} sources ok", "",
             ]
    gr = rep.get("grants")
    if gr and gr.get("alert"):
        lines += [f"> [!important] New grant call for Vietnamese enterprises ({len(gr['alert'])})"]
        lines += [f"> - **{r['level']}**: [{r['title']}]({r['link']}) ({r['funder']}{'; deadline ' + r['deadline'] if r['deadline'] else ''})"
                  for r in gr["alert"]]
        lines += ["> Confirm eligibility and deadline on the funder's page. Full list: [[green-grants-watch]].", ""]
    lines += ["## Top 5", ""]
    if not rep["top5"]:
        lines.append("Quiet day: nothing crossed your thresholds.")
    for i, x in enumerate(rep["top5"], 1):
        tag = SEV[x["severity"]][1] if x["kind"] == "alert" else x["country"] or "Global"
        lines.append(f"{i}. **{x['title']}** ({tag}; {x['trust']['label']}, tier {x['trust']['tier']})")
        if x["kind"] == "alert":
            lines += [f"   - {x['detail']}", f"   - Decision: {x['decision']}", f"   - Desks: {', '.join(x['desks'])}"]
        else:
            lines.append(f"   - Topics: {', '.join(x['topics'])}")
        for j, r in enumerate(x["refs"], 1):
            lines.append(f"   - [{j}] tier {r['tier']} · {r['publisher']} · [{r.get('title') or 'source'}]({r.get('link') or ''})"
                         f" · published {local(r.get('published'), tz, '%Y-%m-%d')} · retrieved {local(r.get('retrieved'), tz)}")
        lines += [f"   - More: {r['publisher']} · [{r['title']}]({r.get('link') or ''})" for r in x.get("related", [])]
    ec = rep.get("ec_cbam")
    if ec:
        lines += ["", "## EC CBAM (official Commission news)", "",
                  f"{len(ec['today'])} new today; {len(ec['pending'])} roadmap items waiting for Claude's analysis. "
                  f"Full list: [[ec-cbam-watch]]; analyses: [[cbam-roadmap]]."]
        lines += [f"- **{r['level']}{' · ' + r['status'] if r['status'] else ''}** [{r['title']}]({r['link']}) ({r['source']}; ec-{r['id']})"
                  for r in ec["pending"] + [x for x in ec["today"] if x not in ec["pending"]]]
    gr = rep.get("grants")
    if gr:
        lines += ["", "## Green grants & calls", "",
                  f"{len(gr['apply'])} open calls for Vietnamese enterprises, {len(gr['today'])} new items today. Full list: [[green-grants-watch]]. "
                  "Confirm eligibility and deadlines on the funder's page."]
        lines += [f"- **{r['level']}** [{r['title']}]({r['link']}) ({r['funder']})" for r in gr["apply"] + [x for x in gr["today"] if x not in gr["apply"]]]
    er = rep.get("event_radar")
    if er:
        c = er["counts"]
        lines += ["", "## Event radar", "",
                  f"{c['Attend']} to attend, {c['Consider']} to consider, {c['Follow up']} to follow up. Full list with reasons: "
                  f"[[event-radar]]. Dates are read from news: confirm with the organiser."]
        for e in er["events"]:
            if e["decision"] != "Consider":
                lines.append(f"- **{e['decision']} · {event_when(e)} · {e['event'] or e['title']}** (score {e['score']:g}): {e['action']}")
    net = rep.get("network")
    if net:
        lines += ["", "## Network watch", "",
                  f"{len(net['items'])} items today from {net['orgs']} associations and {net['people']} people. "
                  f"Details and how to engage: [[{net.get('note', '').removesuffix('.md')}|network watch note]]."]
        for head, _tip, items in network_parts(net):
            lines += ["", f"### {head} ({len(items)})"]
            lines += [f"- **{i['name']}**: [{i['title']}]({i['link']})" for i in items] or ["- Nothing new."]
    for w in rep.get("watches", []):
        lines += ["", f"## {w['title']}", ""]
        if not w["items"]:
            lines.append(f"No matching headlines in the last {w.get('window_days', 3)} days.")
        for x in w["items"]:
            area = f"; {', '.join(x['areas'])}" if x.get("areas") else ""
            area += f"; {w.get('focus_label', 'place')}: {', '.join(x['places'])}" if x.get("places") else ""
            area += f"; companies named: {', '.join(x['companies'])}" if x.get("companies") else ""
            area = f"; event: {x['event']}{area}" if x.get("event") else area
            lines.append(f"- **{x['title']}** ({x['country']}; {x['trust']['label']}, {len(x['refs'])} outlet(s){area})")
            if x.get("speakers"):
                lines.append(f"  - Speakers and guests named: {', '.join(x['speakers'])}")
            for j, r in enumerate(x["refs"], 1):
                lines.append(f"  - [{j}] {r['publisher']}{' ★ trusted' if r.get('jane') == 'trusted' else ''} · [{r['title']}]({r.get('link') or ''}) · "
                             f"published {local(r.get('published'), tz, '%Y-%m-%d')}")
            lines += [f"  - More: {r['publisher']} · [{r['title']}]({r.get('link') or ''})" for r in x.get("related", [])]
    if rep.get("intl"):
        lines += ["", "## Vietnam & Singapore in the international press", ""]
        for x in rep["intl"]:
            lines.append(f"- **{x['title']}** ({x['trust']['label']}, {len(x['refs'])} outlet(s))")
            lines += [f"  - [{j}] {r['publisher']}{' ★ trusted' if r.get('jane') == 'trusted' else ''} · [{r['title']}]({r.get('link') or ''}) · "
                      f"published {local(r.get('published'), tz, '%Y-%m-%d')}" for j, r in enumerate(x["refs"], 1)]
    for s in rep.get("social", []):
        lines += ["", f"## {s['name']}", "", f"Kept {len(s['kept'])} of {s['total']} posts that mention a deal (leads only)."]
        lines += [f"- [{x['title']}]({x['link']}) ({x['platform']})" for x in s["kept"]]
    lines += ["", "## Macro", "", "| Series | Latest | Date | Short change | Long change |", "|---|---|---|---|---|"]
    for t in rep["tiles"]:
        lines.append(f"| {t['name']} | {fmt_num(t['value'], t['decimals'])}{t['unit']} | {t['date']} | "
                     f"{fmt_change(t, t['chg_short'])} ({t['short_label']}) | {fmt_change(t, t['chg_long'])} ({t['long_label']}) |")
    lines += ["", "## Coverage", ""]
    lines += [f"- {c['name']}: {c['status']}" + (f" ({c['error']})" if c["error"] else "") for c in rep["coverage"] if c["status"] != "ok"]
    if not rep["failed"]:
        lines.append("- All sources worked.")
    return "\n".join(lines) + "\n"


def dump_json(rep):
    return json.dumps(rep, ensure_ascii=False, indent=1, default=str)

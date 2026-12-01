#!/usr/bin/env python3
"""News Radar command line. Normally run through ./run.sh.

  radar.py run [--open] [--no-vault]   collect, analyse, write the page, the vault note and the evidence
  radar.py doctor                      test every source and print what works
  radar.py serve [--port 8765]         open the page locally with working feedback buttons
  radar.py network                     only the network watch (associations and people)
  radar.py cbam                        only the EC CBAM watch (official Commission news and pages)
  radar.py grants                      only the green grants watch (calls and sponsorships for ESG projects)
  radar.py dialogue                    only the HCMC business dialogue archive (doithoaidn.hochiminhcity.gov.vn)
"""
import argparse
import json
import shutil
import os
import sys
import webbrowser
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from radar import VERSION  # noqa: E402
from radar.analyze import build_report  # noqa: E402
from radar.collect import collect_all  # noqa: E402
from radar.digest import build_digest, render_note, render_text  # noqa: E402
from radar.markets import fetch_quotes  # noqa: E402
from radar import doithoai, ec_cbam, event_radar, grants, network_watch  # noqa: E402
from radar.net import CERT_SOURCE  # noqa: E402
from radar.render import dump_json, render_html, render_markdown  # noqa: E402

DATA = ROOT / "data"
# Where the notes go. Set RADAR_VAULT to your own vault folder (e.g. export RADAR_VAULT=~/my-vault).
# Unset: notes are written under data/notes/ inside this folder (git-ignored, never committed).
VAULT = Path(os.environ["RADAR_VAULT"]).expanduser() if os.environ.get("RADAR_VAULT") else DATA / "notes"
VAULT_REPORTS = VAULT / "1_Projects" / "News-Radar" / "reports"
DIGESTS = VAULT / "1_Projects" / "News-Radar" / "digests"
NETWORK = VAULT / "1_Projects" / "Network"
CBAM_DIR = VAULT / "1_Projects" / "innohype" / "cbam-sales"
INNOHYPE = VAULT / "1_Projects" / "innohype"
DIALOGUE = VAULT / "3_Resources" / "desks" / "vn" / "hcmc-dialogue"
KEEP_SNAPSHOT_DAYS = 90


def load(name):
    return json.loads((ROOT / "config" / name).read_text(encoding="utf-8"))


def prune_snapshots(today):
    base = DATA / "snapshots"
    if not base.exists():
        return
    cutoff = today - timedelta(days=KEEP_SNAPSHOT_DAYS)
    for d in base.iterdir():
        try:
            if d.is_dir() and date.fromisoformat(d.name) < cutoff:
                shutil.rmtree(d)
        except ValueError:
            continue


def cmd_run(args):
    cfg, watch = load("sources.json"), load("watchlist.json")
    tz = cfg.get("display_utc_offset_hours", 7)
    now = datetime.now(timezone.utc)
    day = now.astimezone(timezone(timedelta(hours=tz))).date()
    print(f"News Radar {VERSION}: collecting (certificates: {CERT_SOURCE})")
    collected = collect_all(cfg, DATA / "snapshots" / day.isoformat())
    rep = build_report(cfg, watch, collected, now)
    rep["markets"] = fetch_quotes(cfg.get("markets", []))
    rep["digests"] = [build_digest(spec, collected["feeds"], DATA / "digests", now, tz) for spec in cfg.get("digests", [])]
    for d in rep["digests"]:
        d["text"] = render_text(d)
        (DATA / "site").mkdir(parents=True, exist_ok=True)
        (DATA / "site" / f"{d['id']}-latest.txt").write_text(d["text"], encoding="utf-8")
        if not args.no_vault:
            DIGESTS.mkdir(parents=True, exist_ok=True)
            (DIGESTS / f"{d['id']}-{d['year']}-W{d['week']:02d}.md").write_text(render_note(d, d["text"]), encoding="utf-8")

    # Network watch first, so the page and the vault note can show it.
    watch_note = None
    if not args.no_vault:
        rep["network"], watch_note = run_network_watch()

    rep["ec_cbam"], cbam_note = run_ec_cbam(cfg, not args.no_vault)
    rep["grants"], grants_note = run_grants(cfg, not args.no_vault)
    dialogue_note = run_dialogue(cfg, not args.no_vault)[1]

    site = DATA / "site"
    site.mkdir(parents=True, exist_ok=True)
    rep["event_radar"], events_note = run_event_radar(cfg, collected, rep.get("network"), now, tz, not args.no_vault)
    html = render_html(rep, tz)
    page = site / f"{day}.html"
    page.write_text(html, encoding="utf-8")
    (site / "index.html").write_text(html, encoding="utf-8")
    (DATA / "runs").mkdir(parents=True, exist_ok=True)
    (DATA / "runs" / f"{day}.json").write_text(dump_json(rep), encoding="utf-8")
    note = None
    if not args.no_vault:
        VAULT_REPORTS.mkdir(parents=True, exist_ok=True)
        note = VAULT_REPORTS / f"{day}.md"
        note.write_text(render_markdown(rep, str(page), tz), encoding="utf-8")
    prune_snapshots(day)

    ok = sum(1 for c in rep["coverage"] if c["status"] == "ok")
    print(f"\nTop items: {len(rep['top5'])} · alerts: {len(rep['alerts'])} · sources ok: {ok}/{len(rep['coverage'])}")
    for x in rep["top5"]:
        print(f"  - [{x['trust']['label']}] {x['title']}")
    for d in rep["digests"]:
        print(f"Digest {d['id']} week {d['week']}: {len(d['items'])} items ({d['collected']} collected this week)")
    print(f"Page: {page}")
    if note:
        print(f"Vault note: {note}")
    if watch_note:
        print(f"Network watch: {watch_note}")
    if events_note:
        print(f"Event radar: {events_note}")
    if cbam_note:
        print(f"EC CBAM watch: {cbam_note}")
    if grants_note:
        print(f"Green grants watch: {grants_note}")
    if dialogue_note:
        print(f"Business dialogue archive: {dialogue_note}")
    if args.open:
        webbrowser.open(page.as_uri())
    return 2 if ok == 0 else 0


def run_network_watch():
    """Daily events, webinars and news for the associations and people in Network/. Never stops the main run."""
    try:
        rep = network_watch.run_watch(NETWORK, DATA / "network_watch.json")
    except Exception as e:  # the radar report matters more than the watch
        print(f"Network watch failed: {type(e).__name__}: {e}")
        return None, None
    out = NETWORK / "watch" / f"{rep['date']}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(network_watch.render_note(rep), encoding="utf-8")
    ev = sum(1 for i in rep["items"] if i["kind"] == "event")
    print(f"Network watch: {rep['new']} new items ({len(rep['items'])} today, {ev} events) from {rep['orgs']} associations and "
          f"{rep['people']} people; {len(rep['problems'])} sources not read")
    rep["note"] = f"1_Projects/Network/watch/{out.name}"
    return rep, out


def run_ec_cbam(cfg, vault):
    """Official CBAM news from the European Commission; roadmap-impact items wait for Claude's analysis. Never stops the main run."""
    if not cfg.get("ec_cbam"):
        return None, None
    try:
        rep = ec_cbam.run(cfg["ec_cbam"], DATA / "ec_cbam.json", CBAM_DIR / "cbam-roadmap.md")
    except Exception as e:  # the radar report matters more than this watch
        print(f"EC CBAM watch failed: {type(e).__name__}: {e}")
        return None, None
    print(f"EC CBAM watch: {rep['new']} new EC items, {len(rep['pending'])} roadmap items waiting for Claude's analysis; "
          f"{len(rep['problems'])} sources not read")
    if not vault:
        return rep, None
    out = CBAM_DIR / "ec-cbam-watch.md"
    out.write_text(ec_cbam.render_note(rep), encoding="utf-8")
    rep["note"] = "1_Projects/innohype/cbam-sales/ec-cbam-watch.md"
    return rep, out


def run_grants(cfg, vault):
    """Green grants, calls and sponsorships for ESG projects (P4G and similar funders). Never stops the main run."""
    if not cfg.get("grants"):
        return None, None
    try:
        rep = grants.run(cfg["grants"], DATA / "grants.json")
    except Exception as e:  # the radar report matters more than this watch
        print(f"Green grants watch failed: {type(e).__name__}: {e}")
        return None, None
    print(f"Green grants watch: {rep['new']} new items, {len(rep['apply'])} open calls to check; {len(rep['problems'])} sources not read")
    if not vault:
        return rep, None
    out = INNOHYPE / "green-grants-watch.md"
    out.write_text(grants.render_note(rep), encoding="utf-8")
    rep["note"] = "1_Projects/innohype/green-grants-watch.md"
    return rep, out


def run_dialogue(cfg, vault):
    """HCMC Business–Government Dialogue: new posts, Q&A PDFs split into questions. Never stops the main run."""
    if not cfg.get("doithoai"):
        return None, None
    try:
        rep = doithoai.run(cfg["doithoai"], DATA / "doithoai.json", DATA / "doithoai" / "files")
    except Exception as e:  # the radar report matters more than the archive
        print(f"Business dialogue archive failed: {type(e).__name__}: {e}")
        return None, None
    if not vault:
        return rep, None
    out, _sessions = doithoai.write_notes(rep, DIALOGUE)
    return rep, out


def cmd_dialogue(_args):
    rep, out = run_dialogue(load("sources.json"), True)
    for p in (rep or {}).get("problems", []):
        print(f"  - not read: {p}")
    if out:
        print(f"Vault note: {out}")
    return 0 if out else 1


def cmd_grants(_args):
    rep, out = run_grants(load("sources.json"), True)
    for r in (rep or {}).get("today", []):
        print(f"  - [{r['level']}] {r['title'][:100]}")
    return 0 if out else 1


def cmd_cbam(_args):
    rep, out = run_ec_cbam(load("sources.json"), True)
    for r in (rep or {}).get("today", []):
        print(f"  - [{r['level']}] {r['title'][:100]}")
    return 0 if out else 1


def run_event_radar(cfg, collected, network, now, tz, vault):
    """Events to attend, consider or follow up; remembered across runs. Never stops the main run."""
    try:
        orgs, _people = network_watch.load_watchlist(NETWORK)
        # Long names, and short names that are not acronyms (an acronym alone matches other organisations).
        names = sorted({n for o in orgs for n in (o["long"], o["name"]) if n and not network_watch.is_acronym(n)})
        feeds = [f for f in collected["feeds"] if f["status"] == "ok"]
        er = event_radar.run(feeds, network, cfg, DATA / "event_radar.json", now, names, tz)
    except Exception as e:  # the radar report matters more than the event radar
        print(f"Event radar failed: {type(e).__name__}: {e}")
        return None, None
    if not er:
        return None, None
    (DATA / "site" / "events.ics").write_text(event_radar.to_ics(er), encoding="utf-8")
    c = er["counts"]
    print(f"Event radar: {c['Attend']} attend, {c['Consider']} consider, {c['Follow up']} follow up "
          f"({er['candidates']} event mentions today, {er['remembered']} events remembered; {len(er['problems'])} searches failed)")
    if not vault:
        return er, None
    out = NETWORK / "events" / "event-radar.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(event_radar.render_note(er), encoding="utf-8")
    er["note"] = "1_Projects/Network/events/event-radar.md"
    return er, out


def cmd_network(_args):
    return 0 if run_network_watch()[1] else 1


def cmd_doctor(_args):
    cfg = load("sources.json")
    print(f"News Radar {VERSION} doctor (certificates: {CERT_SOURCE})")
    collected = collect_all(cfg, DATA / "doctor")
    rows = [r for r in collected["series"] + collected["feeds"] + [collected["hn"], collected["github"]] if r]
    failed = [r for r in rows if r["status"] == "failed"]
    (DATA / "doctor.json").write_text(json.dumps(
        [{k: r[k] for k in ("id", "name", "status", "error", "retrieved")} for r in rows], indent=1), encoding="utf-8")
    print(f"\n{len(rows) - len(failed)} of {len(rows)} sources working.")
    for r in failed:
        print(f"  FAILED {r['name']}: {r['error']}")
    return 1 if failed else 0


def cmd_serve(args):
    from radar.server import serve
    serve(DATA, args.port, load("sources.json").get("markets", []))
    return 0


def main():
    p = argparse.ArgumentParser(description="News Radar")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--open", action="store_true", help="open the page in the browser when done")
    r.add_argument("--no-vault", action="store_true", help="do not write the vault note")
    sub.add_parser("doctor")
    sub.add_parser("network")
    sub.add_parser("cbam")
    sub.add_parser("grants")
    sub.add_parser("dialogue")
    s = sub.add_parser("serve")
    s.add_argument("--port", type=int, default=8765)
    args = p.parse_args()
    return {"run": cmd_run, "doctor": cmd_doctor, "serve": cmd_serve, "network": cmd_network, "cbam": cmd_cbam, "grants": cmd_grants, "dialogue": cmd_dialogue}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())

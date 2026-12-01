"""Offline tests with synthetic data only (no network). Run: ./run.sh test"""
import sys
import tempfile
import unittest
from unittest import mock
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from radar.analyze import (build_report, dedupe, evaluate_triggers, github_radar, keyword_hits, score_news,  # noqa: E402
                           event_top_picks, series_stats, social_leads, watch_items)
from radar.collect import (page_meta, parse_sitemap, parse_bls, parse_cboe_csv, parse_date, parse_eia_daily, parse_feed,  # noqa: E402
                           parse_fred_csv, parse_nyfed, parse_treasury_csv, yoy)
from radar.analyze import first_sentence  # noqa: E402
from radar.digest import build_digest, pick_emoji, render_text  # noqa: E402
from radar.extract import amounts, categorize, geography  # noqa: E402
from radar.render import render_html, render_markdown  # noqa: E402

NOW = datetime(2026, 10, 19, 1, 0, tzinfo=timezone.utc)


def pts(values, start="2026-08-01"):
    d0 = datetime.fromisoformat(start)
    return [((d0 + timedelta(days=i)).date().isoformat(), v) for i, v in enumerate(values)]


def tile(sid, values, unit="%", decimals=2):
    res = {"id": sid, "name": sid, "points": pts(values), "page": "https://fred.stlouisfed.org/series/" + sid,
           "url": "https://example.test/x.csv", "publisher": "FRED", "retrieved": NOW.isoformat(), "snapshot": "/x/data/s.csv"}
    st = series_stats(res, {"id": sid, "name": sid, "unit": unit, "decimals": decimals})
    st["_all"] = res["points"]
    return st


class Parsing(unittest.TestCase):
    def test_fred_csv_both_headers_and_missing_values(self):
        self.assertEqual(parse_fred_csv("observation_date,DGS10\n2026-10-01,5.10\n2026-10-02,.\n2026-10-03,5.20\n", "DGS10"),
                         [("2026-10-01", 5.1), ("2026-10-03", 5.2)])
        self.assertEqual(parse_fred_csv("DATE,X\n2026-01-01,1\n", "X"), [("2026-01-01", 1.0)])
        with self.assertRaises(ValueError):
            parse_fred_csv("<html>error</html>", "X")

    def test_official_provider_parsers(self):
        tre = 'Date,"2 Yr","10 Yr"\n10/16/2026,4.10,4.50\n10/15/2026,4.00,N/A\n'
        self.assertEqual(parse_treasury_csv(tre, "10Y-2Y"), [("2026-10-16", 0.4)])
        self.assertEqual(parse_cboe_csv("DATE,OPEN,HIGH,LOW,CLOSE\n10/16/2026,1,2,1,18.5\n"), [("2026-10-16", 18.5)])
        ny = '{"refRates":[{"effectiveDate":"2026-10-15","percentRate":3.88,"targetRateTo":4.0}]}'
        self.assertEqual(parse_nyfed(ny, "targetRateTo"), [("2026-10-15", 4.0)])
        bls = ('{"status":"REQUEST_SUCCEEDED","Results":{"series":[{"data":[{"year":"2026","period":"M09","value":"336.9"},'
               '{"year":"2025","period":"M13","value":"1"}]}]}}')
        self.assertEqual(parse_bls(bls), [("2026-09-01", 336.9)])
        eia = ("<td class='B6'>&nbsp;&nbsp;2025 Dec-29 to Jan- 2</td> <td class='B3'>3.10</td> <td class='B3'>3.20</td>"
               " <td class='B3'></td> <td class='B3'>3.30</td> <td class='B3'>3.40</td>")
        self.assertEqual(parse_eia_daily(eia), [("2025-12-29", 3.1), ("2025-12-30", 3.2), ("2026-01-01", 3.3), ("2026-01-02", 3.4)])

    def test_yoy_matches_by_date_even_with_a_missing_month(self):
        pts = [("2025-09-01", 100.0), ("2025-11-01", 101.0), ("2026-09-01", 103.0), ("2026-10-01", 104.0), ("2026-11-01", 104.03)]
        self.assertEqual(yoy(pts), [("2026-09-01", 3.0), ("2026-11-01", 3.0)])
        self.assertEqual(parse_bls('{"status":"REQUEST_SUCCEEDED","Results":{"series":[{"data":['
                                   '{"year":"2025","period":"M10","value":"-"}]}]}}'), [])

    def test_rss_atom_and_dates(self):
        rss = (b'<?xml version="1.0"?><rss><channel><item><title>Rate &amp; <b>news</b></title>'
               b'<link>https://a.test/1</link><pubDate>10/19/2026 5:09:00 PM</pubDate></item>'
               b'<item><title>Bad link</title><link>javascript:alert(1)</link></item></channel></rss>')
        items = parse_feed(rss, timezone(timedelta(hours=7)))
        self.assertEqual(items[0]["title"], "Rate & news")
        self.assertEqual(items[0]["published"], "2026-10-19T10:09:00+00:00")
        self.assertEqual(items[1]["link"], "")
        atom = (b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>A</title>'
                b'<link href="https://b.test/2"/><updated>2026-10-18T08:00:00Z</updated><summary>S</summary></entry></feed>')
        a = parse_feed(atom)[0]
        self.assertEqual((a["link"], a["summary"]), ("https://b.test/2", "S"))
        self.assertIsNotNone(parse_date("Fri, 16 Oct 2026 15:00:00 -0400"))


class Rules(unittest.TestCase):
    def test_trigger_rules(self):
        tiles = {"A": tile("A", [4.0] * 20 + [4.25]), "B": tile("B", [5.0] * 10 + [5.0, 5.1, 5.2, 5.3]),
                 "C": tile("C", [0.1] * 10 + [-0.05]), "D": tile("D", [70.0] * 10 + [77.0], unit=" $/bbl"),
                 "E": tile("E", [20, 26.0], unit="")}
        trig = [
            {"id": "a", "series": "A", "rule": "any_change", "window": 10, "severity": "critical", "title": "Fed"},
            {"id": "b", "series": "B", "rule": "change_abs", "window": 5, "threshold": 0.2, "severity": "warning", "title": "10y"},
            {"id": "c", "series": "C", "rule": "sign_change", "window": 5, "severity": "serious", "title": "curve"},
            {"id": "d", "series": "D", "rule": "change_pct", "window": 5, "threshold": 5, "severity": "warning", "title": "oil"},
            {"id": "e", "series": "E", "rule": "level_above", "threshold": 25, "severity": "warning", "title": "vix"},
            {"id": "f", "series": "E", "rule": "level_above", "threshold": 35, "severity": "critical", "title": "panic"},
        ]
        got = {a["id"]: a for a in evaluate_triggers(tiles, trig)}
        self.assertEqual(set(got), {"a", "b", "c", "d", "e"})
        self.assertEqual(evaluate_triggers(tiles, trig)[0]["id"], "a")  # critical first
        self.assertEqual(got["a"]["refs"][0]["tier"], "A")
        self.assertTrue(got["a"]["trust"]["action_grade"])

    def test_keywords_word_boundaries_and_vietnamese(self):
        self.assertEqual(keyword_hits("corporate earnings", {"rate": "x"}), [])
        self.assertTrue(keyword_hits("Fed holds the policy rate", {"policy rate": "x"}))
        self.assertTrue(keyword_hits("Ngân hàng đồng loạt giảm lãi suất", {"lãi suất": "interest rates"}))

    def test_news_scoring_tiers_noise_and_dedupe(self):
        recent = NOW.isoformat()
        feeds = [
            {"lang": "en", "tier": "A", "country": "US", "source_kind": "official", "publisher": "Fed", "retrieved": recent,
             "items": [{"title": "FOMC statement on interest rates", "summary": "", "link": "https://f.test", "published": recent},
                       {"title": "Federal Reserve announces termination of enforcement action with Bank X", "summary": "liquidity",
                        "link": "", "published": recent}]},
            {"lang": "en", "tier": "B", "country": "US", "source_kind": "media", "publisher": "Wire", "retrieved": recent,
             "items": [{"title": "FOMC statement on interest rates", "summary": "", "link": "", "published": recent}]},
        ]
        kw = {"en": {"high": {"FOMC": "Fed", "interest rates": "rates", "liquidity": "liq"}, "medium": {"bank": "banking"},
                     "noise": ["termination of enforcement"]}}
        out = score_news(feeds, kw, NOW)
        self.assertEqual(len(out), 2)  # duplicate headline counted once
        self.assertEqual(out[0]["trust"]["label"], "Official")
        self.assertFalse(out[1]["high"])  # noise rule removes the high-priority match

    def test_github_flags(self):
        gh = {"status": "ok", "items": [
            {"title": "o/a", "summary": "Free access to DeepSeek and Kimi models, no login", "stars": 60000, "forks": 1000,
             "age_days": 10, "owner": "o", "topics": [], "link": "https://github.com/o/a"},
            {"title": "o/b", "summary": "tool", "stars": 100, "forks": 500, "age_days": 5, "owner": "o", "topics": [], "link": ""},
            {"title": "o/c", "summary": "battery model", "stars": 10, "forks": 1, "age_days": 5, "owner": "o", "topics": [], "link": ""}]}
        r = github_radar(gh, {"M.1 Cleantech": ["battery"]})
        self.assertTrue(any("star growth" in f for f in r[0]["flags"]))
        self.assertTrue(any("bait" in f for f in r[0]["flags"]))
        self.assertIn("more forks than stars", r[1]["flags"])
        self.assertTrue(all(any("one owner" in f for f in x["flags"]) for x in r))
        self.assertEqual(r[2]["areas"], ["M.1 Cleantech"])


class Rendering(unittest.TestCase):
    def report(self):
        cfg = {"series": [{"id": "DGS10", "name": "10y", "unit": "%", "decimals": 2, "group": "Rates"}],
               "tech_areas": {"M.2 AI and cybersecurity": ["AI"]}, "known_gaps": ["gold"]}
        watch = {"triggers": [{"id": "b", "series": "DGS10", "rule": "change_abs", "window": 5, "threshold": 0.2,
                               "severity": "warning", "title": "10y moved", "decision": "bonds", "desks": ["Family"]}],
                 "keywords": {"en": {"high": {"inflation": "inflation"}, "medium": {}, "noise": []}}}
        collected = {
            "series": [{"id": "DGS10", "name": "10y", "kind": "series", "tier": "A", "status": "ok", "error": "",
                        "retrieved": NOW.isoformat(), "points": pts([5.0] * 30 + [5.4]), "page": "https://fred.test",
                        "url": "https://fred.test/csv", "publisher": "FRED", "snapshot": "/r/data/snapshots/x.csv"}],
            "feeds": [{"id": "f", "name": "Feed", "kind": "feed", "tier": "B", "status": "ok", "error": "", "lang": "en",
                       "country": "US", "source_kind": "media", "publisher": "Feed", "retrieved": NOW.isoformat(),
                       "items": [{"title": "<script>alert(1)</script> inflation surprise", "summary": "",
                                  "link": "javascript:alert(2)", "published": NOW.isoformat()}]}],
            "hn": {"id": "hn", "name": "HN", "kind": "hn", "tier": "D", "status": "failed", "error": "timeout", "items": []},
            "github": None}
        return build_report(cfg, watch, collected, NOW)

    def test_html_escapes_untrusted_text_and_shows_coverage(self):
        rep = self.report()
        html = render_html(rep)
        self.assertNotIn("<script>alert(1)", html)
        self.assertNotIn('href="javascript', html)
        for part in ("Top 5", "Macro strip", "References", "1 failed", "Not action-grade alone", "<svg class=\"spark\""):
            self.assertIn(part, html)
        self.assertEqual(rep["top5"][0]["kind"], "alert")

    def test_markets_strip_embeds_safe_data(self):
        rep = self.report()
        rep["markets"] = {"fetched": NOW.isoformat(), "quotes": [
            {"id": "x", "name": "Index </script><b>", "short": "X", "group": "Stock indexes", "unit": "", "decimals": 2,
             "value": 100.0, "prev": 99.0, "change": 1.0, "pct": 1.01, "at": NOW.isoformat(), "spark": [99, 100],
             "status": "ok", "error": "", "source": "test", "tier": "C", "link": "https://x.test"}]}
        html = render_html(rep)
        self.assertIn("Markets now", html)
        self.assertIn('id="mkt-data"', html)
        self.assertNotIn("Index </script>", html)  # data cannot close the script tag

    def test_markdown_note_has_frontmatter(self):
        md = render_markdown(self.report(), "/tmp/page.html")
        self.assertTrue(md.startswith("---\ntype: raw\nPARA: Projects"))
        self.assertIn("## Top 5", md)
        self.assertIn("HN: failed (timeout)", md)


class Watches(unittest.TestCase):
    WATCH = {"id": "ma", "title": "M&A", "countries": ["VN", "SG"], "places": ["Vietnam", "Singapore"],
             "markers": ["S$"], "local_names": ["Keppel"],
             "terms": {"en": ["acquisition", "stake", "takeover"], "vi": ["sáp nhập", "thâu tóm"]},
             "exclude": ["sau sáp nhập", "sáp nhập tỉnh"]}

    def feed(self, pub, country, lang, titles, tier="B", owner=None):
        return {"publisher": pub, "owner": owner or pub, "country": country, "lang": lang, "tier": tier, "retrieved": NOW.isoformat(),
                "items": [{"title": t, "summary": "", "link": "https://x.test/" + str(i), "published": NOW.isoformat()}
                          for i, t in enumerate(titles)]}

    def test_scope_exclusions_and_two_outlet_corroboration(self):
        feeds = [
            self.feed("Business Times", "SG", "en", ["Keppel Reit to buy 51% stake in Keppel South Central for S$610.9 million",
                                                       "Airline margins hold up", "Anthropic to commit 5% stake to new fund"],
                      owner="SPH"),
            self.feed("Straits Times", "SG", "en", ["Keppel Reit to buy majority stake in Keppel South Central"], owner="SPH"),
            self.feed("CNA", "SG", "en", ["Keppel Reit buys 51% stake in Keppel South Central"], owner="Mediacorp"),
            self.feed("Wire", "US", "en", ["US bank takeover approved", "Thai group eyes acquisition in Vietnam"]),
            self.feed("CafeF", "VN", "vi", ["Tập đoàn A thâu tóm công ty B", "Tỉnh X sau sáp nhập có 20 xã"]),
        ]
        got = watch_items(feeds, self.WATCH, NOW)
        titles = [x["title"] for x in got]
        self.assertNotIn("US bank takeover approved", titles)          # outside Vietnam and Singapore
        self.assertNotIn("Anthropic to commit 5% stake to new fund", titles)  # global story in a local paper
        self.assertIn("Thai group eyes acquisition in Vietnam", titles)  # foreign outlet, but mentions Vietnam
        self.assertNotIn("Tỉnh X sau sáp nhập có 20 xã", titles)        # administrative merger, not M&A
        keppel = next(x for x in got if x["title"].startswith("Keppel"))
        self.assertEqual(len(keppel["refs"]), 3)
        self.assertTrue(keppel["trust"]["action_grade"])               # SPH (2 papers) + Mediacorp = 2 owners
        same_owner = watch_items(feeds[:2], self.WATCH, NOW)            # Business Times + Straits Times only
        self.assertFalse(next(x for x in same_owner if x["title"].startswith("Keppel"))["trust"]["action_grade"])
        single = next(x for x in got if x["title"].startswith("Tập đoàn"))
        self.assertFalse(single["trust"]["action_grade"])

    def test_vc_watch_money_terms_and_technology_areas(self):
        vc = {"id": "vc", "title": "VC", "countries": ["VN", "SG"], "places": ["Vietnam", "Singapore", "Southeast Asia"],
              "terms": {"en": ["raises $", "Series A", "venture capital"], "vi": ["gọi vốn"]},
              "exclude": ["raises concerns"], "tag_areas": True}
        feeds = [self.feed("e27", "SG", "en", ["Singapore battery startup raises $12m Series A",
                                               "Regulator raises concerns over Singapore venture capital rules",
                                               "US AI startup raises $500m"]),
                 self.feed("CafeF", "VN", "vi", ["Startup AI Việt gọi vốn 5 triệu USD"])]
        got = watch_items(feeds, vc, NOW, areas={"M.1 Cleantech": ["battery"], "M.2 AI and cybersecurity": ["AI"]})
        by = {x["title"]: x for x in got}
        self.assertEqual(by["Singapore battery startup raises $12m Series A"]["areas"], ["M.1 Cleantech"])
        self.assertIn("Startup AI Việt gọi vốn 5 triệu USD", by)
        self.assertNotIn("US AI startup raises $500m", by)                                # not Vietnam or Singapore
        self.assertNotIn("Regulator raises concerns over Singapore venture capital rules", by)  # excluded phrase

    def test_events_watch_groups_an_event_and_ranks_speakers(self):
        ev = {"id": "events", "title": "Events", "places": ["Vietnam"], "sort": "rank",
              "terms": {"vi": ["diễn đàn", "hội thảo"]}, "require": {"topic": ["FDI", "đổi mới sáng tạo"]},
              "events": {"AEF": ["Diễn đàn Kinh tế Mùa thu"]},
              "speakers": [["Prime Minister", 10, ["Thủ tướng"]], ["Deputy PM", 9, ["Phó Thủ tướng"]],
                           ["VIFC", 8, ["VIFC"]], ["City leader", 7, ["Chủ tịch UBND"]]],
              "top5_min_outlets": 2, "top5_min_rank": 7}
        feeds = [self.feed("Tuổi Trẻ", "VN", "vi", ["Diễn đàn Kinh tế Mùa thu 2026 bắt đầu, hút FDI công nghệ cao",
                                                    "Diễn đàn Kinh tế Mùa thu: Chủ tịch UBND TP.HCM và VIFC bàn dòng FDI"]),
                 self.feed("VietnamPlus", "VN", "vi", ["Diễn đàn Kinh tế mùa thu 2026: hội tụ FDI và đổi mới sáng tạo"], owner="VNA"),
                 self.feed("SGGP", "VN", "vi", ["Phó Thủ tướng dự hội thảo đổi mới sáng tạo",
                                                "Diễn đàn văn nghệ cuối tuần"])]               # no topic word
        got = watch_items(feeds, ev, NOW)
        self.assertEqual(len(got), 2)
        self.assertTrue(got[0]["title"].startswith("Phó"))                               # rank 9 before rank 8
        dpm = next(x for x in got if x["title"].startswith("Phó"))
        self.assertEqual(dpm["speakers"], ["Deputy PM"])                                 # "Phó Thủ tướng" is not the Prime Minister
        aef = next(x for x in got if x["event"] == "AEF")
        self.assertEqual(aef["title"], "Diễn đàn Kinh tế Mùa thu: Chủ tịch UBND TP.HCM và VIFC bàn dòng FDI")  # best-attended leads
        self.assertEqual(len(aef["refs"]), 2)                                            # one reference per outlet
        self.assertEqual(len(aef["related"]), 1)                                         # Tuổi Trẻ's other headline
        self.assertEqual(aef["rank"], 8)
        self.assertTrue(aef["trust"]["action_grade"])
        top = event_top_picks([{"kind": "news", "title": "x"}] * 5, [{"id": "events", "items": got}], [ev])
        self.assertEqual(top[-1]["title"], aef["title"])                                 # big event replaces the weakest pick
        self.assertIn("Event: AEF", top[-1]["topics"])

    def test_cbam_watch_global_terms(self):
        cbam = {"id": "cbam", "title": "CBAM", "places": ["Vietnam"], "global_terms": ["CBAM"],
                "terms": {"en": ["CBAM", "anti-dumping"], "vi": ["chống bán phá giá"]}}
        feeds = [self.feed("DG TAXUD", "EU", "en", ["New resources available for CBAM verifiers",
                                                    "US anti-dumping duty on Chinese steel",
                                                    "EU anti-dumping probe into Vietnam steel"]),
                 self.feed("VnEconomy", "VN", "vi", ["Điều tra chống bán phá giá thép"])]
        titles = {x["title"] for x in watch_items(feeds, cbam, NOW)}
        self.assertEqual(titles, {"New resources available for CBAM verifiers",       # CBAM counts anywhere
                                  "EU anti-dumping probe into Vietnam steel",          # trade defence only if Vietnam
                                  "Điều tra chống bán phá giá thép"})

    def test_each_story_shown_once(self):
        it = lambda t: {"title": t}
        rep = {"top5": [it("A")], "official": [it("A"), it("B")], "vietnam": [it("B"), it("C")],
               "watches": [{"id": "esg", "items": [it("A"), it("D")]}]}
        rep = dedupe(rep, ["top5", "esg", "official", "vietnam"])
        self.assertEqual([x["title"] for x in rep["watches"][0]["items"]], ["D"])
        self.assertEqual([x["title"] for x in rep["official"]], ["B"])
        self.assertEqual([x["title"] for x in rep["vietnam"]], ["C"])
        self.assertEqual(rep["dupes"]["vietnam"], {"official": 1})

    def test_sitemap_reader(self):
        xml = (b'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>https://example.test</loc></url>'
               b'<url><loc>\n https://example.test/tin-mau-d1.html \n</loc><lastmod>2026-10-21</lastmod></url></urlset>')
        self.assertEqual(parse_sitemap(xml), [("https://example.test/tin-mau-d1.html", "2026-10-21")])  # home page skipped
        html = '<meta property="og:title" content="Tin m&#7851;u" /><meta property="og:description" content="Mô tả" />'
        self.assertEqual(page_meta(html), ("Tin mẫu", "Mô tả"))

    def test_politics_watch_focus_places_and_companies(self):
        pol = {"id": "pol_vn", "title": "Politics", "places": ["Vietnam"], "terms": {"vi": ["bổ nhiệm", "khởi tố"]},
               "exclude": ["bóng đá"], "companies": ["Công ty Mẫu"],
               "focus": {"Thủ Đức": ["Thủ Đức"], "Đà Nẵng": ["Đà Nẵng", "Quảng Nam"]}}
        feeds = [self.feed("Báo A", "VN", "vi", ["Tỉnh Y bổ nhiệm giám đốc sở",
                                                 "Đà Nẵng bổ nhiệm phó chủ tịch phụ trách Quảng Nam cũ",
                                                 "Khởi tố cựu lãnh đạo Công ty Mẫu",
                                                 "Thủ Đức bổ nhiệm chủ tịch phường",
                                                 "Câu lạc bộ bóng đá bổ nhiệm huấn luyện viên"])]
        got = watch_items(feeds, pol, NOW)
        titles = [x["title"] for x in got]
        self.assertNotIn("Câu lạc bộ bóng đá bổ nhiệm huấn luyện viên", titles)   # excluded word
        self.assertEqual(set(titles[:2]), {"Đà Nẵng bổ nhiệm phó chủ tịch phụ trách Quảng Nam cũ",
                                           "Thủ Đức bổ nhiệm chủ tịch phường"})    # focus places first
        self.assertEqual(titles[2], "Khởi tố cựu lãnh đạo Công ty Mẫu")           # then a named company
        self.assertEqual(got[2]["companies"], ["Công ty Mẫu"])
        by = {x["title"]: x for x in got}
        self.assertEqual(by["Đà Nẵng bổ nhiệm phó chủ tịch phụ trách Quảng Nam cũ"]["places"], ["Đà Nẵng"])
        self.assertEqual(by["Tỉnh Y bổ nhiệm giám đốc sở"]["places"], [])
        esg = {"id": "esg", "title": "ESG", "any_place": True, "terms": {"en": ["ISSB", "green bond"]},
               "focus": {"Singapore": ["Singapore"]}}
        got_esg = watch_items([self.feed("ESG Today", "GLOBAL", "en", ["EU adopts ISSB-aligned rules", "Singapore bank issues green bond",
                                                                       "Oil price rises"])], esg, NOW)
        self.assertEqual([x["title"] for x in got_esg], ["Singapore bank issues green bond", "EU adopts ISSB-aligned rules"])
        corridor = {"id": "corridor", "title": "Corridor", "any_place": True, "lang_counts_as": {"vi": "Vietnam"},
                    "require": {"Singapore": ["Singapore", "VSIP"], "Vietnam": ["Vietnam", "VSIP"]},
                    "terms": {"en": ["technology transfer", "factory"], "vi": ["khu công nghiệp"]},
                    "focus": {"Tech transfer / licensing": ["technology transfer"]}}
        got_c = watch_items([self.feed("CNA", "SG", "en", ["Singapore firm signs technology transfer deal in Vietnam",
                                                           "Singapore firm opens factory in Malaysia"]),
                             self.feed("CafeF", "VN", "vi", ["Nhà đầu tư Singapore mở rộng khu công nghiệp",
                                                             "Khu công nghiệp mới ở Long An"])], corridor, NOW)
        self.assertEqual({x["title"] for x in got_c}, {"Singapore firm signs technology transfer deal in Vietnam",
                                                       "Nhà đầu tư Singapore mở rộng khu công nghiệp"})  # both sides named
        self.assertEqual(next(x for x in got_c if x["lang"] == "en")["places"], ["Tech transfer / licensing"])
        world = watch_items(feeds, {**pol, "langs": ["en"]}, NOW)
        self.assertEqual(world, [])                                               # language filter

    def test_social_posts_without_deal_words_are_dropped(self):
        listening = [{"name": "Social M&A", "status": "ok", "error": "", "watch_id": "ma", "retrieved": NOW.isoformat(),
                      "source_status": {"reddit": "ok"},
                      "items": [{"title": "Lewis Hamilton calls for Singapore F1 track changes", "summary": "", "link": "", "platform": "reddit"},
                                {"title": "Grab takeover talk in Singapore", "summary": "", "link": "https://r.test", "platform": "reddit"}]}]
        s = social_leads(listening, [self.WATCH])[0]
        self.assertEqual((s["total"], [x["title"] for x in s["kept"]]), (2, ["Grab takeover talk in Singapore"]))
        self.assertEqual(s["kept"][0]["trust"]["label"], "Unverified")


class Digest(unittest.TestCase):
    SPEC = {"id": "nz", "title": "ĐIỂM TIN \"NET ZERO\"", "feeds": ["vne"], "max_items": 5, "per_source_max": 5,
            "terms": {"vi": ["xe điện", "phát thải"]}, "emoji_rules": [["🚗", ["xe điện", "EV"]]]}

    def feed(self, items):
        return {"id": "vne", "status": "ok", "lang": "vi", "publisher": "VnExpress, business", "short": "VnExpress",
                "items": [{"title": t, "summary": s, "link": l, "published": p} for t, s, l, p in items]}

    def test_collects_across_runs_and_respects_the_week(self):
        import tempfile
        mon = datetime(2026, 10, 19, 1, 0, tzinfo=timezone.utc)  # Monday 08:00 in Vietnam, ISO week 43
        with tempfile.TemporaryDirectory() as tmp:
            day1 = self.feed([("Xe điện Trung Quốc phủ sóng châu Âu", "(VnExpress) - Các dòng xe điện đang chiếm lĩnh thị trường. Câu hai.",
                               "https://v.test/1", mon.isoformat()),
                              ("Giá vàng hôm nay", "", "https://v.test/2", mon.isoformat()),
                              ("Tin tuần trước về phát thải", "", "https://v.test/0", (mon - timedelta(days=2)).isoformat())])
            d1 = build_digest(self.SPEC, [day1], tmp, mon)
            day2 = self.feed([("Việt Nam giảm phát thải trong nông nghiệp", "", "https://v.test/3", (mon + timedelta(days=1)).isoformat())])
            d2 = build_digest(self.SPEC, [day2], tmp, mon + timedelta(days=1))
        self.assertEqual((d1["week"], d1["collected"], d2["collected"]), (43, 1, 2))  # item 1 kept from day 1
        self.assertEqual(d2["items"][0]["title"], "Việt Nam giảm phát thải trong nông nghiệp")  # Vietnam bonus ranks it first
        text = render_text(d2)
        self.assertTrue(text.startswith('ĐIỂM TIN "NET ZERO" – TUẦN 43/2026\n📅 Cập nhật ngày: 20/10/2026'))
        self.assertIn("🚗 Xe điện Trung Quốc phủ sóng châu Âu\n🔗 https://v.test/1\n➡️ Các dòng xe điện đang chiếm lĩnh thị trường. (VnExpress)", text)

    def test_weak_terms_exclusions_and_merged_duplicates(self):
        import tempfile
        mon = datetime(2026, 10, 19, 1, 0, tzinfo=timezone.utc)
        spec = {**self.SPEC, "terms": {"vi": ["LNG", "ESG", "xe điện"]}, "weak_terms": ["ESG", "xe điện"], "exclude": ["tai nạn"]}
        a = self.feed([("Khởi công dự án điện LNG hơn 40.000 tỷ đồng tại Quảng Trị", "", "https://a.test/1", mon.isoformat()),
                       ("Doanh nghiệp vào Top 50 ESG", "", "https://a.test/2", mon.isoformat()),
                       ("Tai nạn xe điện trên phố", "", "https://a.test/3", mon.isoformat())])
        b = {**self.feed([("EVN khởi công nhà máy điện LNG hơn 40.000 tỷ đồng ở Quảng Trị", "", "https://b.test/1", mon.isoformat())]),
             "id": "vnp", "short": "VietnamPlus"}
        with tempfile.TemporaryDirectory() as tmp:
            d = build_digest({**spec, "feeds": ["vne", "vnp"]}, [a, b], tmp, mon)
        self.assertEqual(len(d["items"]), 1)                       # ESG alone (0.5) and the accident are dropped
        self.assertEqual(sorted(d["items"][0]["sources"]), ["VietnamPlus", "VnExpress"])

    def test_vietnamese_first_then_international_in_english(self):
        import tempfile
        mon = datetime(2026, 10, 19, 1, 0, tzinfo=timezone.utc)
        spec = {**self.SPEC, "feeds": ["vne", "cb"], "terms": {"vi": ["xe điện"], "en": ["solar", "net zero"]},
                "max_items": 5, "max_international": 1}
        vi = self.feed([("Xe điện tăng trưởng mạnh", "", "https://v.test/1", mon.isoformat())])
        en = {"id": "cb", "status": "ok", "lang": "en", "publisher": "Carbon Brief", "short": "Carbon Brief",
              "items": [{"title": "Solar and net zero record in China", "summary": "", "link": "https://cb.test/1", "published": (mon + timedelta(hours=5)).isoformat()},
                        {"title": "Solar boom in India", "summary": "", "link": "https://cb.test/2", "published": mon.isoformat()}]}
        with tempfile.TemporaryDirectory() as tmp:
            d = build_digest(spec, [en, vi], tmp, mon + timedelta(hours=6))
        self.assertEqual([x["lang"] for x in d["items"]], ["vi", "en"])      # Vietnamese first; 1 international max
        self.assertEqual(d["items"][1]["title"], "Solar and net zero record in China")  # kept in English
        self.assertEqual(d["items"][1]["geo"], "Quốc tế")
        text = render_text(d)
        self.assertLess(text.index("Xe điện"), text.index("🌐 QUỐC TẾ (bản gốc tiếng Anh)"))
        self.assertNotIn("EN:", text)

    def test_lead_and_emoji_helpers(self):
        self.assertEqual(first_sentence("(Chinhphu.vn) - Câu đầu tiên đủ dài để được giữ lại nguyên vẹn. Câu thứ hai."),
                         "Câu đầu tiên đủ dài để được giữ lại nguyên vẹn.")
        self.assertEqual(pick_emoji("A review of policy", [["🚗", ["EV"]]]), "🌱")


class Extract(unittest.TestCase):
    def test_amounts_in_vietnamese_and_english_formats(self):
        got = [(a["kind"], a["value"]) for a in amounts("Dự án LNG hơn 40.000 tỷ đồng, tập đoàn 3,2 triệu tỷ đồng, 2 tỷ USD, 300 MW, 1,2 GW")]
        self.assertEqual(got, [("VND bn", 40000.0), ("VND bn", 3200000.0), ("USD mn", 2000.0), ("MW", 300.0), ("MW", 1200.0)])
        en = [(a["kind"], a["value"]) for a in amounts("nets US$6.6M; buys for S$610.9 million; raises $1.5b; costs $12", "en")]
        self.assertEqual(en, [("USD mn", 6.6), ("SGD mn", 610.9), ("USD mn", 1500.0)])  # bare "$12" ignored

    def test_category_and_geography(self):
        cats = [{"name": "Năng lượng tái tạo", "emoji": "☀️", "terms": ["điện gió", "điện mặt trời"]},
                {"name": "Chính sách và hợp tác", "emoji": "🏛️", "terms": ["kiểm soát xuất khẩu", "COP31"]}]
        self.assertEqual(categorize("Cà Mau phát triển điện gió và điện mặt trời", cats)[0], "Năng lượng tái tạo")
        self.assertEqual(categorize("Giá vàng hôm nay", cats), ("Khác", "🌱"))
        self.assertEqual(geography("Cà Mau hướng tới trung tâm năng lượng"), "Việt Nam")
        self.assertEqual(geography("Trung Quốc kiểm soát xuất khẩu công nghệ"), "Quốc tế")
        self.assertEqual(geography("Việt Nam và Nhật Bản thông qua cơ chế JCM"), "Việt Nam & quốc tế")



class EcCbamTest(unittest.TestCase):
    """EC CBAM watch with made-up pages and feeds (no network)."""

    CFG = {"change_words": ["postponed", "amended"],
           "milestones": [{"id": "M1", "label": "Declaration 2027", "words": ["annual declaration"]},
                          {"id": "M3", "label": "De minimis", "words": ["de minimis"]}],
           "pages": [{"short": "Test page", "url": "https://ec.test/cbam"}], "feeds": [], "lists": []}

    def test_classify_levels(self):
        from radar import ec_cbam as ec
        self.assertEqual(ec.classify("First annual declaration postponed", self.CFG)["milestones"], ["M1"])
        self.assertEqual(ec.classify("CBAM rules amended for chemicals", self.CFG)["level"], "Check")
        self.assertEqual(ec.classify("Customs news on e-commerce", self.CFG)["level"], "Info")

    def test_page_lines_and_news_list(self):
        from radar import ec_cbam as ec
        html = ('<nav><p>Menu menu menu menu menu menu</p></nav><main><p>Last update 1 Nov 2026 and more text here</p>'
                '<li><a href="/doc/x_en">Implementing Regulation on default values published</a></li><p>short</p>'
                '<a href="/news/cbam-de-minimis-threshold-assessment-2026-09-30_en">CBAM De Minimis Threshold Assessment</a></main>')
        lines = ec.page_lines(html, "https://ec.test/cbam")
        self.assertEqual(lines[0], ("Implementing Regulation on default values published", "https://ec.test/doc/x_en"))
        self.assertEqual(len(lines), 2)
        items = ec.list_items(html, "https://ec.test/news", r"^/news/")
        self.assertEqual(items[0]["published"][:10], "2026-09-30")

    def test_page_baseline_then_new_line_then_analysed(self):
        from radar import ec_cbam as ec
        pages = ["<main><p>CBAM annual declaration due 30 September 2027</p></main>",
                 "<main><p>CBAM annual declaration due 30 September 2027</p><p>The CBAM de minimis threshold is amended</p></main>"]
        with tempfile.TemporaryDirectory() as d, mock.patch.object(ec, "fetch", side_effect=[p.encode() for p in pages]):
            state, note = Path(d) / "s.json", Path(d) / "roadmap.md"
            first = ec.run(self.CFG, state, note)
            self.assertEqual(first["new"], 0)  # first visit = baseline only
            second = ec.run(self.CFG, state, note)
            self.assertEqual(second["new"], 1)
            r = second["pending"][0]
            self.assertEqual((r["level"], r["milestones"], r["kind"]), ("Roadmap impact", ["M3"], "page"))
            note.write_text(f"Impact log: ec-{r['id']} analysed", encoding="utf-8")
            self.assertIn(r["id"], ec.analysed_ids(note))
            self.assertIn("Analysis pending (1)", ec.render_note(second))


class GrantsTest(unittest.TestCase):
    """Green grants watch with made-up feeds (no network)."""

    CFG = {"call_words": ["call for proposals", "apply now", "deadline", "RFP"], "green_words": ["climate", "solar"],
           "money_words": ["million"], "places": {"Vietnam": ["Vietnam"], "Developing countries": ["developing countries"],
                                                   "Other ASEAN country": ["Indonesia"]},
           "vn_eligible": ["Vietnam", "Developing countries"], "enterprise_words": ["SMEs", "companies"],
           "tender_words": ["RFP"], "ngo_only_words": ["NGOs"], "topics": {"Energy": ["solar"]}, "pages": [],
           "feeds": [{"short": "List", "url": "https://l.test/feed", "strict": True}, {"short": "Funder", "url": "https://f.test/feed"}]}

    def test_levels_for_vietnamese_enterprises(self):
        from radar import grants as g
        t = g.tag("Call for proposals: solar mini-grids for SMEs in Vietnam. Deadline: 15 December 2026", self.CFG)
        self.assertEqual((t["level"], t["applicant"], t["topics"], t["deadline"]), ("VN enterprise", "enterprises", ["Energy"], "15 December 2026"))
        self.assertEqual(g.tag("RFP: climate training programme (Vietnam)", self.CFG)["level"], "VN enterprise")   # tender firms bid for
        self.assertEqual(g.tag("Call for proposals: climate grants for developing countries", self.CFG)["level"], "VN eligible · check applicant")
        self.assertEqual(g.tag("Call for proposals for NGOs in Vietnam on climate", self.CFG)["level"], "Open call")  # NGO only
        self.assertEqual(g.tag("Call for proposals: solar SMEs in Indonesia", self.CFG)["level"], "Open call")        # other country only
        self.assertEqual(g.tag("Awards night in Mumbai", self.CFG)["level"], "Funder news")

    def test_strict_list_and_alert(self):
        from radar import grants as g
        rss = lambda titles: ("<rss><channel>" + "".join(f"<item><title>{x}</title><link>https://x.test/{abs(hash(x))}</link></item>"
                                                       for x in titles) + "</channel></rss>").encode()
        bodies = [rss(["Apply now: climate grants for SMEs in developing countries", "Apply now: youth arts grants (United States)"]),
                  rss(["Fund invests 20 million in solar", "Team news"])]
        with tempfile.TemporaryDirectory() as d, mock.patch.object(g, "fetch", side_effect=bodies):
            r = g.run(self.CFG, Path(d) / "s.json")
        self.assertEqual(sorted(x["title"] for x in r["items"]), ["Apply now: climate grants for SMEs in developing countries", "Fund invests 20 million in solar"])
        self.assertEqual((len(r["apply"]), len(r["alert"])), (1, 1))
        self.assertIn("Open for Vietnamese enterprises (1)", g.render_note(r))
        from radar.render import grant_alert_html
        self.assertIn("New grant call for Vietnamese enterprises (1)", grant_alert_html(r))

class TradeWatchTest(unittest.TestCase):
    def test_own_feeds_other_feeds_and_market_cap(self):
        """Made-up data: own market feeds need no Vietnam mention; other feeds must name a market; each market is capped."""
        def f(fid, market, tier, titles):
            return {"id": fid, "market": market, "tier": tier, "lang": "en", "country": "GLOBAL", "publisher": fid,
                    "retrieved": "", "items": [{"title": t, "link": "", "summary": "", "published": "2026-01-0%dT00:00:00+00:00" % (i + 1)}
                                               for i, t in enumerate(titles)]}
        watch = {"own_feeds": ["us"], "market_cap": 2, "any_place": False, "places": ["Vietnam"],
                 "focus": {"EU": ["EU"]}, "terms": {"en": ["tariff"]}}
        out = watch_items([f("us", "US", "A", ["Steel tariff alpha", "Shoe tariff bravo", "Wood tariff charlie"]),
                           f("press", "", "B", ["Vietnam notes EU tariff", "Vietnam domestic tariff memo"])], watch)
        titles = [x["title"] for x in out]
        self.assertEqual(sum(x["places"] == ["US"] for x in out), 2)
        self.assertIn("Vietnam notes EU tariff", titles)
        self.assertNotIn("Vietnam domestic tariff memo", titles)


if __name__ == "__main__":
    unittest.main()


class NetworkWatch(unittest.TestCase):
    """Synthetic notes and pages only."""

    def test_names_and_watchlist(self):
        import tempfile
        from radar import network_watch as nw
        self.assertEqual(nw.person_name("Lê Văn A (Andy Le): Chair, Example Org"), ("Lê Văn A", "Andy Le"))
        self.assertEqual(nw.person_name("Sam Tan (SVCA): CEO, SVCA"), ("Sam Tan", ""))
        self.assertEqual(nw.person_name("Dr Jo Lim: President"), ("Jo Lim", ""))
        self.assertEqual(nw.short_name("XCA: Example Chamber Association"), "XCA")
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            (base / "orgs").mkdir()
            (base / "profiles").mkdir()
            (base / "orgs" / "xca.md").write_text('---\ntags: [network, org, association]\nwatch: true\ncountry: Singapore\nwebsite: "https://xca.test"\n---\n'
                                                   "# XCA: Example Chamber\n\n- Events: https://xca.test/events\n", encoding="utf-8")
            (base / "orgs" / "other.md").write_text("---\ntags: [network, org]\n---\n# Other\n", encoding="utf-8")
            (base / "profiles" / "sam-tan.md").write_text('---\ntags: [network, profile, association]\nwatch: true\nworks_at: "[[xca]]"\n---\n'
                                                          "# Sam Tan: CEO, XCA\n", encoding="utf-8")
            orgs, people = nw.load_watchlist(base)
        self.assertEqual([o["name"] for o in orgs], ["XCA"])
        self.assertEqual(orgs[0]["pages"], ["https://xca.test/events", "https://xca.test"])
        self.assertEqual(people[0]["org_name"], "XCA")
        self.assertEqual(people[0]["country"], "Singapore")

    def test_mentions_kind_and_links(self):
        from radar import network_watch as nw
        sam = {"slug": "sam-tan", "name": "Sam Tan", "alias": "", "org_name": "XCA", "org_long": "Example Chamber", "employers": ["Acme"]}
        self.assertTrue(nw.person_mentioned({"title": "Sam Tan of XCA opens Vietnam forum"}, sam, strict=True))
        self.assertTrue(nw.person_mentioned({"title": "Acme CEO Sam Tan speaks"}, sam, strict=True))
        self.assertFalse(nw.person_mentioned({"title": "Sam Tan wins match"}, sam, strict=True))
        self.assertTrue(nw.person_mentioned({"title": "Chủ tịch Sam Tan nói về doanh nghiệp"}, sam, strict=False))
        self.assertFalse(nw.person_mentioned({"title": "Ca cổ Nụ Hồng - Sam Tan - YouTube"}, sam, strict=False))
        sea = {"name": "SEAS", "long": "Sustainable Energy Association of Singapore", "country": "Singapore"}
        self.assertFalse(nw.org_mentioned({"title": "Warming seas worry scientists"}, sea))
        self.assertFalse(nw.org_mentioned({"title": "SEAS cruise review"}, sea))
        self.assertTrue(nw.org_mentioned({"title": "SEAS launches Singapore solar paper"}, sea))
        self.assertTrue(nw.org_mentioned({"title": "Sustainable Energy Association of Singapore names council"}, sea))
        self.assertEqual(nw.long_name("SingCham Vietnam (Singapore Chamber of Commerce Vietnam)"), "Singapore Chamber of Commerce Vietnam")
        self.assertEqual(nw.kind_of("Hội thảo thuế 2026"), "event")
        self.assertEqual(nw.kind_of("New board elected"), "update")
        html = ('<a href="/events/vn-webinar">Vietnam market entry webinar 2026</a><a href="/login">Member login page</a>'
                '<a href="https://facebook.com/xca">Our Facebook page here</a><a href="https://other.test/x">Another site link</a>')
        self.assertEqual(nw.page_links(html, "https://xca.test/events"),
                         [("Vietnam market entry webinar 2026", "https://xca.test/events/vn-webinar")])
        self.assertIn("ceid=VN:vi", nw.news_url('"A"', "Vietnam"))

    def test_same_day_runs_add_up(self):
        import tempfile
        from unittest import mock
        from radar import network_watch as nw
        org = {"slug": "xca", "name": "XCA", "long": "", "country": "Singapore", "pages": []}
        hits = iter([[{"title": "XCA Singapore forum one", "link": "https://n.test/1", "published": None, "summary": ""}],
                     [{"title": "XCA Singapore forum two", "link": "https://n.test/2", "published": None, "summary": ""}]])
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(nw, "load_watchlist", return_value=([org], [])), \
                mock.patch.object(nw, "fetch", return_value=b""), \
                mock.patch.object(nw, "parse_feed", side_effect=lambda _b: next(hits)):
            state = Path(d) / "s.json"
            nw.run_watch(Path(d), state, now=NOW)
            rep = nw.run_watch(Path(d), state, now=NOW + timedelta(hours=3))
        self.assertEqual(rep["new"], 1)
        self.assertEqual([i["link"] for i in rep["items"]], ["https://n.test/1", "https://n.test/2"])

    def test_render_note(self):
        from radar import network_watch as nw
        rep = {"date": "2026-10-23", "orgs": 1, "people": 1, "pages": 2, "problems": ["XCA page: 403"],
               "items": [{"who": "xca", "who_kind": "org", "name": "XCA", "title": "Vietnam webinar", "link": "https://xca.test/e",
                          "published": None, "source": "website", "kind": "event"}]}
        note = nw.render_note(rep)
        self.assertIn("## Events and webinars (1)", note)
        self.assertIn("[[xca|XCA]]", note)
        self.assertIn("## Could not read", note)

    def test_report_shows_network(self):
        from radar.render import network_html, network_parts
        net = {"orgs": 1, "people": 1, "note": "1_Projects/Network/watch/2026-10-23.md", "problems": [],
               "items": [{"who": "xca", "who_kind": "org", "name": "XCA", "title": "Vietnam webinar", "link": "https://xca.test/e",
                          "published": None, "source": "website", "kind": "event"},
                         {"who": "sam-tan", "who_kind": "person", "name": "Sam Tan", "title": "Sam Tan named CEO", "link": "https://n.test/1",
                          "published": "2026-10-22T01:00:00+00:00", "source": "news", "kind": "update"}]}
        self.assertEqual([len(x[2]) for x in network_parts(net)], [1, 1, 0])
        html = network_html(net)
        self.assertIn("Events and webinars (1)", html)
        self.assertIn("2026-10-22", html)


class CryptoWatch(unittest.TestCase):
    """The digital-assets watch in the real config, checked with synthetic headlines."""

    def test_value_chain_tags(self):
        import json
        from radar.analyze import watch_items
        cfg = json.loads((Path(__file__).resolve().parents[1] / "config" / "sources.json").read_text(encoding="utf-8"))
        w = next(x for x in cfg["watches"] if x["id"] == "crypto")
        feed = {"id": "t", "lang": "en", "country": "GLOBAL", "tier": "B", "publisher": "Test", "owner": "Test", "retrieved": NOW.isoformat(),
                "items": [{"title": "Singapore bank launches stablecoin custody service", "summary": "", "link": "https://t.test/1",
                           "published": NOW.isoformat()},
                          {"title": "Post-quantum cryptography standard adopted by banks", "summary": "", "link": "https://t.test/2",
                           "published": NOW.isoformat()},
                          {"title": "Bitcoin price prediction for next week", "summary": "", "link": "https://t.test/3",
                           "published": NOW.isoformat()},
                          {"title": "Ransomware hits a hospital", "summary": "", "link": "https://t.test/4", "published": NOW.isoformat()}]}
        out = {x["title"]: x["places"] for x in watch_items([feed], w, NOW)}
        self.assertIn("Exchanges, custody & stablecoins", out["Singapore bank launches stablecoin custody service"])
        self.assertIn("Cryptography & security", out["Post-quantum cryptography standard adopted by banks"])
        self.assertNotIn("Bitcoin price prediction for next week", out)
        self.assertNotIn("Ransomware hits a hospital", out)


class EventRadar(unittest.TestCase):
    TODAY = date(2026, 10, 26)

    def test_reads_event_dates(self):
        from radar.event_radar import event_status, find_dates
        t = self.TODAY
        self.assertEqual(find_dates("Hội thảo CBAM sẽ diễn ra ngày 5-6/11 tại TP.HCM", t), [date(2026, 11, 5)])
        self.assertEqual(find_dates("Forum on 12 November 2026 in Singapore", t), [date(2026, 11, 12)])
        self.assertEqual(find_dates("Summit, Jan 15-16, Singapore", t), [date(2027, 1, 15)])   # next year: closest ahead
        self.assertEqual(find_dates("ngày 3 tháng 12 năm 2026", t), [date(2026, 12, 3)])
        self.assertEqual(find_dates("6 ngày nữa, các quỹ đầu tư đến TP.HCM", t), [date(2026, 11, 1)])
        self.assertEqual(find_dates("1/3 dân số; three decades of growth; may 2 billion", t), [])  # no fractions or 'decades'
        self.assertEqual(event_status("Diễn đàn khai mạc sáng nay", t, t), ("today", t))
        self.assertEqual(event_status("Diễn đàn đã diễn ra ngày 20/10", t, t), ("past", date(2026, 10, 20)))
        self.assertEqual(event_status("Hội thảo sẽ diễn ra, mời đăng ký tham dự", t, t), ("upcoming?", None))

    def test_scores_and_decides(self):
        from radar.event_radar import update_calendar
        spec = {"thresholds": {"attend": 7, "consider": 4.5, "follow_up": 6}, "exclude": ["hoa hậu"], "audience": ["doanh nghiệp xuất khẩu"],
                "topics": {"CBAM": {"weight": 4, "goal": "meet exporters", "words": ["CBAM"]},
                           "Law": {"weight": 2, "words": ["thuế"]}},
                "places": {"TP.HCM": {"weight": 2, "words": ["TP.HCM"]}, "Hà Nội": {"weight": 1, "words": ["Hà Nội"]}}}
        watch = {"events": {"AEF": ["Diễn đàn Kinh tế Mùa thu"]}, "speakers": [["Minister", 8, ["Bộ trưởng"]]]}
        c = lambda title, pub, link: {"title": title, "summary": "", "link": link, "published": "2026-10-26T01:00:00+00:00",
                                      "publisher": pub, "owner": pub, "via": "feed"}
        store = {}
        shown = update_calendar([
            c("Hội thảo CBAM cho doanh nghiệp xuất khẩu tại TP.HCM ngày 12/11, Bộ trưởng dự", "A", "https://a.test/1"),
            c("Hội thảo thuế tại Hà Nội ngày 20/11", "A", "https://a.test/2"),                     # low fit: skipped
            c("Hội thảo CBAM trực tuyến ngày 18/11", "B", "https://b.test/1"),                     # online, CBAM: consider
            c("Hội thi hoa hậu doanh nhân CBAM ngày 1/11", "B", "https://b.test/2"),               # excluded
        ], store, spec, watch, [], self.TODAY)
        by = {e["title"]: e for e in shown}
        attend = by["Hội thảo CBAM cho doanh nghiệp xuất khẩu tại TP.HCM ngày 12/11, Bộ trưởng dự"]
        self.assertEqual((attend["decision"], attend["date"]), ("Attend", date(2026, 11, 12)))
        self.assertIn("meet exporters", attend["action"])
        self.assertEqual(by["Hội thảo CBAM trực tuyến ngày 18/11"]["decision"], "Consider")
        self.assertEqual(len(shown), 2)
        self.assertEqual(len(store["events"]), 4 - 1)                                            # excluded never stored
        # Next day: the same event in another outlet adds a reference, not a new event.
        again = update_calendar([c("Hội thảo CBAM cho doanh nghiệp xuất khẩu tại TP.HCM ngày 12/11, Bộ trưởng dự", "C", "https://c.test/1")],
                                store, spec, watch, [], self.TODAY + timedelta(days=1))
        self.assertEqual(again[0]["outlets"], 2)

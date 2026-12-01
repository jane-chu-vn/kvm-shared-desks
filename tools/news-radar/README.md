---
type: project
PARA: Projects
status: active
tags: [news-radar, code]
created: 2026-10-19
updated: 2026-10-19
---

# News Radar (local)

Jane's morning desk: a one-page report at 7:00 with what may change a decision, the macro numbers, official announcements, Vietnam policy headlines and a tech radar. Every item carries its references below it. Plan and decisions: `1_Projects/News-Radar/plan.md` (in Diem Chu's vault).

## Core-team copy (kvm-shared-desks, 2026-12-01)

This is the build of Diem Chu's radar, copied without its `data/` folder (snapshots, reports, feedback stay on each machine).
1. Python 3.10+ only; no other install (certifi is added automatically). Run `./run.sh test` first: 46 offline tests.
2. **Where notes go:** set `export RADAR_VAULT=~/your-vault`. The vault paths in this README (`1_Projects/...`, `3_Resources/...`) are then created inside your vault. Without `RADAR_VAULT`, notes go to `data/notes/` here (git-ignored).
3. **Network watch** reads `1_Projects/Network/orgs/` and `profiles/` notes with `watch: true` in your vault; with none, it reports 0 entities.
4. **Business check** (`scripts/business-check.sh`) runs only when `RADAR_VAULT` is set and the `claude` CLI is installed; `NO_AI=1` skips it.
5. Optional `FRED_API_KEY` in your environment (never in a file in this repo).
6. Change sources and words in `config/sources.json` through a pull request, so all members get the same radar.

## Use it

| What | Command (in this folder) |
|---|---|
| Build today's report and open it | `./run.sh` |
| Open it with working Useful/Noise buttons | `./run.sh serve` (Ctrl+C to stop) |
| Check which sources work | `./run.sh doctor` |
| Network watch only (events, webinars, news of watched associations and people) | `./run.sh network` (also part of every run; note in `1_Projects/Network/watch/`) |
| Green grants watch only (calls, sponsorships for ESG projects) | `./run.sh grants` (also part of every run; note in `1_Projects/innohype/green-grants-watch.md`) |
| EC CBAM watch only (official Commission CBAM news, roadmap impact) | `./run.sh cbam` (also part of every run; note in `1_Projects/innohype/cbam-sales/ec-cbam-watch.md`) |
| Digital assets watch (crypto, blockchain, cryptography value chain) | section **Crypto** in the menu; words and feeds in `config/sources.json` (watch `crypto`) |
| HCMC business dialogue archive only (ITPC conferences: every company question and official answer) | `./run.sh dialogue` (also part of every run; notes in `3_Resources/desks/vn/hcmc-dialogue/`) |
| Run the tests (made-up data, no internet) | `./run.sh test` |
| Daily 7:00 run: switch on / off | `./run.sh schedule-install` / `./run.sh schedule-remove` |

Outputs: the page in `data/site/` (`index.html` = latest), the vault note in `1_Projects/News-Radar/reports/`, the evidence (exact source files) in `data/snapshots/` (kept 90 days), the full run in `data/runs/`, your feedback in `data/feedback.jsonl`. `data/` is not committed to git.

**7:00 schedule and macOS privacy:** background jobs cannot read `Documents` unless the program is allowed. The schedule runs Python directly, so the permission needed is: System Settings › Privacy & Security › Full Disk Access › + `/Library/Frameworks/Python.framework/Versions/3.14/bin/python3.14`. Trade-off: every Python script on this Mac then gets that access. Without it, run `./run.sh` yourself each morning.

## VC & PE watch (PE added 2026-10-21)

Venture rounds, private equity deals and fund raises in Vietnam and Singapore, tagged VC, PE or Fund raise. Global PE firms (KKR, Warburg Pincus, TPG and others) tag a story but do not make it local: the story must still name Vietnam or Singapore, or a Vietnam-focused or Singapore-based investor. The firm list is a seed: edit `watches` → `vc` → `local_names` and `focus`.

## Markets now: indexes, gold and oil (added 2026-10-21)

The first section on the page: Dow Jones, S&P 500, Nikkei 225, KOSPI, STI, VN-Index, gold (global, SJC bar, PNJ ring) and oil (Brent, WTI), each with change against the previous close, an intraday line and the time of the last price. Opened as a file, it shows the prices from report time; opened with `./run.sh serve`, it refreshes every minute (Refresh and Pause buttons; it pauses while the tab is hidden). Sources: Yahoo Finance (unofficial, tier C), SSI iBoard with VNDirect as fallback (VN-Index), PNJ (Vietnam gold; unit inferred). Prices may be delayed by about 15 minutes; not for trading. Vietnam retail fuel prices are not available yet (see known gaps). Edit the list under `markets` in `config/sources.json`.

## Reading the page

A menu stays at the top while you scroll, grouped as Decide, Home: VN & SG, Deals, World, Sustainability, Markets and Radar, with a count for each section; the section on screen is highlighted. Every section folds (click its title); the page remembers what you folded. "Fold all" and "Open all" are on the right. Long lists show the first stories and a "Show more" button; each story shows its source on one line, with the full references and the Useful/Noise buttons folded below. The "↑ Top" button appears after you scroll down.

**Each story appears once.** A story stays in the first section that has it (Top 5, then Corridor, Rules, Politics VN, Politics SG, M&A, VC, Politics world, ESG, Official, Vietnam); later sections say how many stories were left out because they are already shown above. **ESG** (daily) covers rules and money: disclosure, green finance, carbon markets, CBAM, greenwashing. **Net Zero** (weekly, right after ESG) covers the energy-transition economy: power, renewables, LNG, EVs and industry.

## Home markets: Vietnam and Singapore (added 2026-10-21)

Innohype's first bricks are Vietnam and Singapore, so the menu's second group is **Home: VN & SG**: Corridor leads, **Rules VN·SG** (new and draft laws, decrees, circulars, regulator rules and tax changes, tagged Legal, Tax, IP & tech or Finance; a story needs a rule word and a pillar word; 14-day window for the Government's policy and law pages), Politics VN and **Politics SG** (government, Parliament, ministers, regulators). Singapore government sites have no working news feeds yet, so Singapore comes from The Straits Times, CNA and The Business Times.

## CBAM & exporters: Innohype Partners (added 2026-10-25)

Follows Partners Play A1 (CBAM and Scope 3 readiness for Vietnamese exporters; `1_Projects/innohype/net-zero-corridor-strategy.md`). The section sits after Corridor and before Rules, so CBAM stories show here first. EU CBAM rule words (CBAM, carbon border, EU ETS, default values, authorised declarant) count from any country; trade defence (anti-dumping, safeguard), EVFTA, Scope 3 and steel, aluminium, cement and fertiliser export stories need Vietnam. Each story is tagged EU rule, Trade defence, CBAM sectors or Buyer data / Scope 3. New sources: **EU Taxation & Customs (DG TAXUD, official, 21 days kept)**, Carbon Pulse (paywalled, headlines only) and VnEconomy Thị trường xuất nhập khẩu. The exporter company list is a seed (unverified): replace it with your lead list under `watches` → `cbam` → `companies`. Rules VN·SG now also has a **Climate & trade** pillar (carbon market, GHG inventory, green taxonomy, environment tax, trade defence, rules of origin, DPPA), and CBAM and trade-defence words lift a story into Top 5.

## EC CBAM watch: official Commission news (added 2026-11-08)

Menu **Decide → EC CBAM**, right after Top 5. Every run reads the European Commission's own sources: the DG TAXUD news feed and its CBAM-filtered news list, the DG CLIMA news feed and the EC press-release feed (latest 10 only), and compares four CBAM pages with the last run (communication and news, legislation and guidance, certificate price, definitive regime); every new line on a page is an item. The first visit of a page only records a baseline. Each item is matched against the **12 roadmap milestones** (declaration 30 Sep 2027, certificate sales, 50 t threshold, holding 50%, default values, benchmarks to 2034, verification, declarant and Registry, downstream scope, carbon price abroad, emissions data, new legal acts) and labelled **Roadmap impact**, **Check** (CBAM change word, no known milestone) or **Info**. Roadmap items stay *analysis pending* until Claude writes the analysis in `1_Projects/innohype/cbam-sales/cbam-roadmap.md` (Impact log, with the item's `ec-` id). Vault note: `1_Projects/innohype/cbam-sales/ec-cbam-watch.md`. Run alone: `./run.sh cbam`. Edit sources, milestones and words under `ec_cbam` in `config/sources.json` (change the roadmap table with them). EUR-Lex (Official Journal) has no CBAM feed: a new act shows up when the Commission adds it to the legislation page.

## International press: Nikkei Asia and other trusted sources (added 2026-11-09)

New daily sources (Jane): **Nikkei Asia** (★ your trusted source), **Reuters** and **Bloomberg** (both limited to Vietnam, Singapore and ASEAN), **Financial Times Asia-Pacific**, **The Economist Asia**, **South China Morning Post** (Asia, Economy; owned by Alibaba Group) and **The Diplomat**. Nikkei Asia, Reuters and Bloomberg are read through Google News, because Nikkei's own feed has no dates and Reuters and Bloomberg have no public feed; most are paywalled, so the radar shows headlines only. FT and Nikkei Asia have the same owner (Nikkei Inc.) and count as one outlet when confirming a story. They feed Top 5 and every topic watch, plus a new section **Vietnam & Singapore in the international press** (menu Markets → "VN·SG intl press"): stories from foreign outlets that name Vietnam (first) or Singapore, up to 12 a day. Vietnamese outlets stay first in the Vietnam section. Not added: DealStreetAsia (paywalled, feed down), East Asia Forum (blocked), Asia Times (mixed reliability).

## Green grants & calls (added 2026-11-08)

Menu **Decide → Green grants**. Grants, calls for proposals, prizes and sponsorships for ESG and climate projects from P4G and similar funders. **Feeds:** fundsforNGOs (kept only if it is an open call AND green AND names an eligible place), GEAPP, PIDG, Earthshot Prize, Rockefeller Foundation, EnDev, UK FCDO climate news, GGGI. **Pages compared with the last run** (no feed): P4G call for partnership applications (Vietnam is a P4G partner country; closed on 2026-11-08), UK PACT apply now (incl. Vietnam-UK PACT and the ASEAN-UK Green Transition Fund), Temasek Foundation grants, SWITCH-Asia grants (EU), EU International Partnerships Vietnam (Global Gateway), Australian Embassy Vietnam. **Grants for Vietnamese enterprises (2026-11-08, Jane):** **VN enterprise** = open call that names Vietnam or a region that includes Vietnam (ASEAN/Southeast Asia, Mekong, Asia-Pacific, developing countries) AND names companies, SMEs or startups, or is a tender firms bid for; **VN eligible · check applicant** = same place rule, applicant not stated; calls only for NGOs or only for another country (e.g. Indonesia) go to **Open call**; **Funder news** = money moved, no call. A new VN call shows as a **banner above Top 5** and at the top of the daily vault note. Five Google News searches (English and Vietnamese, tier C, strict filter) add calls the funder feeds miss. Deadlines are read from the text: confirm on the funder's page. **NATIF (added 2026-11-13, Jane):** NATIF RSS feed, 5 NATIF pages (thông báo, hỗ trợ lãi suất, tài trợ/đặt hàng, phiếu hỗ trợ tài chính, chương trình) and a Google News NATIF search, tagged with context "Việt Nam doanh nghiệp" so a new NATIF call shows as **VN enterprise** (banner). Purpose: line up KVM and client projects for the next NATIF round (2027). Vault note: `1_Projects/innohype/green-grants-watch.md`. Run alone: `./run.sh grants`. Edit under `grants` in `config/sources.json`. Not readable (blocked or no feed, tested 2026-11-08): Green Climate Fund, GEF and Small Grants Programme, Climate Investment Funds, NDC Partnership, IKI, EU Funding & Tenders, IKEA Foundation, Bloomberg Philanthropies, ClimateWorks, Australian DFAT, Partnerships for Infrastructure, Aus4Innovation.

## Securities regulator and exchanges: UBCKNN, HNX (added 2026-11-09)

**UBCKNN / SSC (ssc.gov.vn)** has no RSS and its portal needs JavaScript, so the radar opens it with headless Google Chrome (`radar/browser.py`, source `vn_ssc`), reads the newest ~25 articles with their dates (news, Ministry of Finance circulars on securities and crypto-asset reporting, bond and share offering licences, sanctions, monthly market data) and treats them as official (tier A). They show in **Official**, and in **Rules VN·SG** (14-day window) and other sections when the words match. **HNX (hnx.vn)** official RSS: announcements from the exchange (`hnx_exchange`) and training events (`hnx_events`); read with the Mac's own curl because the HNX server sends an incomplete certificate chain. Needs Google Chrome installed (`doctor` shows the error if not). Not readable yet: HOSE (hsx.vn), VSDC (vsdc.vn), Bộ Tài chính (mof.gov.vn), SBV (sbv.gov.vn) are JavaScript pages without RSS; they can use the same Chrome reader once Jane picks the pages.

## HCMC Business–Government Dialogue (added 2026-11-27)

**Source:** [doithoaidn.hochiminhcity.gov.vn](https://doithoaidn.hochiminhcity.gov.vn/), run by ITPC for the HCMC People's Committee (official, tier A). About twice a month ITPC holds a dialogue conference on one topic (tax, customs, social insurance, labour, banking, health, investment registration, e-commerce...). The site has no RSS; its notice list is plain HTML. Each conference gets an invitation (date, place, registration form), sometimes the slides, and the **Q&A appendix ("Phụ lục 1")**: a PDF on Google Drive with every company question and the agency's answer.

**Daily page:** new posts show in **Official** (source `vn_doithoai_hcmc`, 14 days kept). They rarely match the keyword list, so the source has `base_score: 1` and its posts are **pinned**: never cut by Official's 8-story limit, never in Top 5 on their own. **Archive:** every run, `radar/doithoai.py` reads the notice list, opens new posts, downloads new Drive PDFs (and files inside Drive folders) to `data/doithoai/files/`, extracts the text with PyMuPDF (`~/.local/pdfenv`, run isolated) and splits each Q&A appendix into questions: company and tax code, question, answering agency, answer, laws cited. Images and Word files are linked, not read. A file that fails (timeout, cut off, broken font) is tried again on the next run. Vault notes: `3_Resources/desks/vn/hcmc-dialogue/README.md` (index, upcoming conferences), `sessions/<date>-<topic>.md` (one table per conference) and `synthesis.md` (Claude's cross-session summary, written on request; the script never overwrites it). First run 2026-11-27: 12 conferences (08/05–13/11/2026), 434 questions. Only the current year's list is on the page; older posts (ids below 378) are not read. Edit under `doithoai` in `config/sources.json`.

## ITPC portal: HCMC trade and investment promotion (added 2026-11-27)

**Source:** [itpc.hochiminhcity.gov.vn](https://itpc.hochiminhcity.gov.vn/), the website of ITPC (Trung tâm Xúc tiến Thương mại và Đầu tư TP.HCM), the centre that also runs the Business–Government Dialogue above. It has no RSS and no sitemap, but its news lists are plain HTML with dates, so the radar reads them directly, without the browser (`"format": "html_page"` in `config/sources.json`; reader `parse_portal_dom` in `radar/browser.py`). Two sources: `vn_itpc_news` (**ITPC's own news**, official tier A, 7 days: investment promotion conferences such as HCMC–Singapore and Japan, the ILS Forum, trade matching, market reports) and `vn_itpc_econ` (**ITPC's pick of Vietnamese economic news**, tier B, 3 days, `watch_only`: mostly reposted from other newspapers, so it feeds the topic watches only and never Top 5; check the original outlet before quoting).

**On the page:** the lists give only a headline and a date, so the radar also reads each recent article's own description (`fetch_summary`), which lets the watches match topic words. A story shows in the section where it matches (for example Forums & events, CBAM, Politics VN), not in a section of its own; stories that match no watch word are counted in the coverage list but not shown. To show every ITPC news item the way the dialogue posts are shown, add `"base_score": 1` to `vn_itpc_news` (the stories are then pinned: never cut by Official's 8-story limit, never in Top 5 on their own). Undated links (the events widget in the sidebar) are left out.

## Tax & Customs XNK: export-market tax and customs watch (added 2026-12-01)

Menu **Home: VN & SG → Tax & Customs XNK**, right after CBAM (a story already shown above, for example in CBAM, is not repeated). Plans, bills, proposals and rules from export markets that may affect Vietnamese importers and exporters. **Official (tier A):** US Federal Register (CBP, USTR, documents naming Vietnam, presidential documents on tariffs) and USTR news; EU DG Trade and Council of the EU; UK HMRC, Trade Remedies Authority and Parliament bills. **Google News only (tier C, lead only):** China, Japan, Dubai/UAE, Singapore, plus a US search for measures naming Vietnam: no working official feed was found on 2026-12-01. Not covered: US Congress bills, EUR-Lex proposals. Up to 8 stories per market (official first, then stories naming Vietnam), 50 in all; extra stories are left out. Official feeds keep 14 days (Council 7, presidential documents 30). A headline can be only a proposal: check the official text, status and effective date before telling a client. Edit the words under `watches` → `trade`; the sources are the feeds starting with `tr_`.

## Forums & events (added 2026-10-26)

Section **Events** (Home group): forums, summits and conferences in Vietnam or Singapore on **FDI, M&A, innovation, green finance or the financial centre (VIFC)**. A named event (AEF, VBF, VRDF, Singapore FinTech Festival, Ecosperity, SIEW and others) becomes **one entry** with one reference per outlet; the outlet's other headlines fold under "More headlines on this event". Events are ranked by **who speaks or attends**, read from headlines and summaries: top leaders 10, Deputy PM 9, minister or central bank governor 8, VIFC 8, city or province leader 7, World Bank/IFC/ADB 7, ambassador 6, big investor 6, business leaders 5, experts 3. "Phó", "Deputy" or "Vice" before a title does not count as the title. An event with **3+ independent outlets and rank 7+ enters Top 5**. Edit the event names and weights under `watches` → `events` (the seed list is unverified). Thanh Niên's economy feed was added at the same time.

## Financial centres: VIFC in HCMC and Đà Nẵng (added 2026-10-30)

Section **Financial centres** (Home group, after Events): news on Vietnam's International Financial Centre, which has two sites, Ho Chi Minh City and Đà Nẵng. Each story is tagged by site (HCMC, Đà Nẵng) and topic (Rules & licences, Members & investors, Other centres such as Singapore or Dubai). Vietnamese stories count as Vietnam; English stories must name Vietnam, so news about other financial centres stays out. VIFC stories show here first, before Rules VN·SG. The event radar also searches daily for VIFC forums in HCMC and Đà Nẵng. Edit under `watches` → `ifc` in `config/sources.json`.

**Update 2026-11-27 (Jane): Hà Nội and dedicated VIFC sources.** New site tag **Hà Nội**: not a VIFC site under Nghị quyết 222/2025/QH15, but it hosts the decisions (Government, VIFC Executive Council, Ministry of Finance), the national IFC conferences and the capital's own plan to be a financial services centre by 2035. New sources so the section updates every day: **VIFC-HCMC official site** (`vn_vifc_hcmc`, vifc.gov.vn/vi/news, tier A; no RSS, read with headless Chrome like UBCKNN, dates from "Ngày đăng: dd/mm/yyyy") and four Google News searches (tier C, watch only): VIFC Vietnam (vi), VIFC Đà Nẵng, Hà Nội financial centre, VIFC in English. Outlets with a place in their name (e.g. "Báo và Phát thanh Truyền hình Hà Nội") are cut from search titles so they do not tag a story by place. Đà Nẵng has no separate VIFC website (checked 2026-11-27); its news comes from the searches and the city papers. The event radar also searches for financial-centre forums in Hà Nội. Up to 20 stories a day.

## Event radar: attend, consider, follow up (added 2026-10-26)

Second item in the menu (*Decide* group, "Events to attend"). Every run looks for forums, summits, conferences and webinars in all the radar's feeds, your associations' event pages (network watch) and 24 Google News searches (`event_radar` → `searches`, last 30 days), reads the **event date** from the text ("ngày 5-6/11", "12 November", "6 ngày nữa", "sáng nay") and **remembers events across days** (`data/event_radar.json`), so an event announced weeks ahead stays on the list until it has passed.

Each event gets a **score with its reasons**: topic (CBAM & net zero 4; IP & licensing 4, with IP trainings from Cục Sở hữu trí tuệ, HCMC/Đồng Nai DOST, IPOS and WIPO searched daily; green finance, SG–VN corridor, VIFC 3; FDI, exporters, M&A/PE/VC, innovation, law & tax 2; economic policy, family office 1; capped at 6) + place (HCMC 2, Singapore 1.5, Hà Nội and Đồng Nai 1, online 1) + speaker rank ÷ 4 (weights from the Events watch) + audience (exporters, investors, CFOs) 1 + organiser in your network 2 + extra outlets up to 1.5 + registration open 0.5.

- **Attend** (coming up, 7+): goal for Innohype, who to meet, register-by date, then a post as Diễm Chu.
- **Consider** (coming up, 4.5+): check the programme first.
- **Follow up** (held today or recently, 6+, with senior speakers or 3+ outlets): message speakers, ask for slides, share a view.
- Events outside your places (and not online) are skipped.

Outputs: the page section, the vault note `1_Projects/Network/events/event-radar.md` and a calendar file `data/site/events.ics` (dated Attend and Consider events; import into Google or Apple Calendar). **Dates come from news headlines: confirm on the organiser's page before you book.** Weights and searches are a first proposal: edit them under `event_radar` in `config/sources.json`.

## Political watch (added 2026-10-21)

Two sections: **Vietnam** (stories naming TP.HCM with Thủ Đức, Đà Nẵng, Đồng Nai or Hà Nội come first, then stories naming a big company) and **USA, China, Singapore, ASEAN**. Sources: Báo Chính phủ and Nhân Dân (official), VietnamPlus, VnExpress, Tuổi Trẻ, Thanh Niên, SGGP, Người Lao Động, CNA and The Straits Times. These feeds are used only by the watch, not by Top 5. Edit the places, the old Thủ Đức ward names (unverified) and the company list under `watches` → `pol_vn` in `config/sources.json`. A company named in political news is a lead, not proof of a link to the government.

## ESG watch (added 2026-10-21)

Daily section for ESG rules and reporting (ISSB, CSRD, Vietnam and Singapore rules), green bonds and loans, carbon credits, CBAM and greenwashing. Sources: VnEconomy Kinh tế xanh, Eco-Business, ESG Today, ESG Dive, plus the Business Times ESG and NetZero.vn feeds of the weekly digest. Added 2026-11-08: **GGGI** (Global Green Growth Institute, official) and **EU Global Gateway** news (read from the Commission's DG INTPA feed, because the EEAS Global Gateway page has no feed); new words Global Gateway, green growth, climate finance, tăng trưởng xanh. Vietnamese news first, then Vietnam, Singapore or ASEAN, then global. Edit under `watches` → `esg` in `config/sources.json`.

## Corridor leads and your trusted sources (added 2026-10-21)

- **Corridor leads** (first section after Top 5): Singapore companies entering Vietnam, technology transfer and licensing, VSIP and industrial-park investors, Vietnamese founders setting up in Singapore. A story must name both Singapore and Vietnam (a Vietnamese-language story counts as Vietnam). Edit under `watches` → `corridor`.
- **Your trusted sources**: e27 and Báo Đầu tư carry "★ your trusted source" in the references and rank a little higher. Their truth label stays "Plausible" until a second outlet or an official document confirms. Mark more with `"jane_rating": "trusted"` on a feed in `config/sources.json`.
- **Báo Đầu tư** has empty RSS feeds, so the radar reads its monthly news sitemap and the title of the newest 40 articles.

## What to edit

- `config/watchlist.json`: your decisions and alert thresholds. **The current values are samples.**
- `config/sources.json`: the source list, tiers and keywords for technology areas.
- Optional: a free FRED key (fred.stlouisfed.org, "API Keys") makes two more series work. Put `export FRED_API_KEY=...` in your shell profile; the scheduled run reads it only if you also add it to the schedule, so ask Claude to wire it in.

## How it decides what is true

- Tier A data (official files) = **Confirmed**: the number is read straight from the saved source file.
- Tier A text (official outlets) = **Official**: proves what the authority said or decided, not that its claims are true.
- Tier B (one reputable outlet) = **Plausible**: not action-grade alone.
- Tier C and D (encyclopedias, social, GitHub stars) = **Unverified**: leads only.
- A failed source is shown as failed, never as "quiet".

No AI is used in this version (cost $0). Not investment or legal advice.

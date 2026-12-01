# CLAUDE.md

Private core-team repo (3 people) holding the `vn-desks` Claude Code plugin: Vietnamese tax, legal and market-research desks, plus the News Radar tool. Docs for members are in Vietnamese ([README.md](README.md), [CONTRIBUTING.md](CONTRIBUTING.md), [GOVERNANCE.md](GOVERNANCE.md)). Write member-facing content in Vietnamese; code and code comments in English.

## Git rules (strict)

- **Never** add `Co-Authored-By: Claude ...` or any Claude/Anthropic trailer to commit messages. Claude must not appear as a contributor in this repo's history.
- **Never** add "Generated with Claude Code" or any AI attribution to commits, PR titles or PR descriptions.
- Never commit directly to `main`. Branch (e.g. `tax/nd-xxx-2026`, `legal/...`, `research/...`), then open a PR. A **different** member reviews (two-key rule). Never merge a PR yourself.
- Use `.github/pull_request_template.md` for PR bodies.

## Layout

- `.claude-plugin/marketplace.json` — marketplace manifest (`kvm-shared-desks`).
- `plugins/vn-desks/` — the plugin; version in `.claude-plugin/plugin.json`.
  - `skills/vn-{tax,legal,research}-desk/SKILL.md` — desk skills.
  - `agents/{tax,law}-researcher.md` — read-only researcher subagents.
  - `desks/_shared/desk-standard.md` — rules every desk follows. Read it before editing any desk.
  - `desks/vn/{tax,legal,research}/` — registers, modules, `verification-log.md` per desk.
- `tools/news-radar/` — Python 3.10+ stdlib app (certifi only). `data/` is local-only and git-ignored.
- `CHANGELOG.md`, `TWO-KEY-CHECKS.md` — release notes and second-key check log.

## Editing desk content

Every new or changed register row needs: document, article, short quote, official 📜 link, check date, and a status label **V / V- / U** (🔎 secondary source ⇒ U). Also add a line to that desk's `verification-log.md`. Check the document is still in force and for newer amendments.

## Never commit

- Client or personal data: client names, tax codes, real contract amounts, files, emails, phone numbers.
- API keys or passwords (e.g. `FRED_API_KEY` stays in the environment).
- PDF/Word/Excel files of legal texts — links and short quotes only.
- Anything under `tools/news-radar/data/` or `private/`.

Scan the diff for these before every commit. Web searches use generic keywords only, never client names.

## News Radar

Run from `tools/news-radar/`:

- `./run.sh test` — offline unit tests (run after any code change).
- `./run.sh doctor` — check sources.
- `./run.sh` — build today's report. Set `RADAR_VAULT` to write notes to a vault; otherwise `data/notes/`.
- Sources/watch words live in `config/sources.json` and `config/watchlist.json`; change them via PR.

## Releases

Monthly: bump `version` in `plugins/vn-desks/.claude-plugin/plugin.json`, update `CHANGELOG.md` and the version line in `README.md`.

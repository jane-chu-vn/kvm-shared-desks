---
status: active
tags: [desks, standard, tax, legal]
shared-version: 0.1.0
imported: 2026-12-01
---
# Desk standard: common rules for every desk

Every desk in this plugin (`vn-tax-desk`, `vn-legal-desk`, later others) follows these rules. A desk skill only adds what is specific to it.

## 1. Names and folders
- **Skill name:** `<cc>-<domain>-desk`; `<cc>` = jurisdiction code, lowercase (`vn`, `sg`, `eu`, ...).
- **Data folder:** `desks/<cc>/<domain>/` (law register, verification log, templates). Shared files in `desks/_shared/`.
- **Researcher subagents are shared:** `tax-researcher` (tax), `law-researcher` (all other law).

## 2. Routing
Tax point → `<cc>-tax-desk`. Any other legal point → `<cc>-legal-desk`. If no desk covers it: say "not covered, needs local counsel".

## 3. Corridor method (two or more countries)
Run each country's desk separately, then join them: country A side | country B side | treaty effect | what to do in which order. Never cite one country's law as if it applied in the other.

## 4. Hard rules (all desks)
- **No citation, no claim.** No rate, threshold, deadline, cap or article number from memory. If nothing official supports a point: "No verified source found".
- **Status per claim:** **V** (verified on the official text: quote + link + date), **V-** (official page found but the article text could not be opened; the user opens the link), **U** (unverified). Rows older than 90 days are re-verified before use.
- **Two-key rule (shared repo):** a row counts as fully checked (**V✓✓**) only when a second member has independently opened the 📜 link and logged it in `TWO-KEY-CHECKS.md`. Until then, open the link yourself before quoting it to a client.
- **Right version for the date** of the transaction; check the latest amendment; drafts and announcements are "announced, not law".
- **Links with every item:** 📜 official text or regulator first, 🔎 trusted secondary second. Store links and short quotes; never download or commit law texts or PDFs.
- **Five lenses** when the answer supports a decision: legal, tax, business ecosystem, supply chain, geopolitical outlook; say which lens is missing.
- **Standards section** for any ESG, compliance, green-finance, export or readiness piece: ISO / TCVN / sector scheme, current edition, tag L (legal duty) / B (legal benefit) / C (contract only), official link.
- **Special cases → written confirmation** from the authority (VN: công văn). The user sends; Claude never sends.
- **Privacy:** generic web searches only; never put client names, company names, amounts or personal data into a search or into this repository.
- **Language:** answer in the user's language; keep law titles in their original language.
- **Disclaimer** at the end of client-facing output (AI-assisted research for review by a licensed adviser; not legal or tax advice).
- **Penalty exposure in every client proposal and readiness piece:** for each duty, show penalty text + article, fine range (individual vs organisation), extra sanctions, limitation period, status, link, from `desks/vn/legal/penalty-register.md`. Show it as the client's risk, never as a scare sales line; enforcement likelihood is U unless known.

## 5. Answer shape (all desks)
Short answer · Legal basis table (claim | citation | V / V- / U | date checked | link) · Analysis · Penalty exposure (client pieces) · Corridor (if more than one country) · Five lenses · Risks and open questions for the licensed adviser · Confidence (High / Medium / Low, and why).

#!/bin/bash
# After each radar run: Claude reads today's flash + EC CBAM watch, writes warnings for KVM and Innohype.
# Output: 1_Projects/innohype/business-warnings.md (rewritten each run). Skip with NO_AI=1.
set -uo pipefail
[ -n "${RADAR_VAULT:-}" ] || { echo "Business check skipped: set RADAR_VAULT to your vault folder."; exit 0; }
VAULT="$(cd "${RADAR_VAULT/#\~/$HOME}" && pwd)"
cd "$VAULT" || exit 0
[ "${NO_AI:-0}" = "1" ] && { echo "Business check skipped (NO_AI=1)."; exit 0; }
command -v claude >/dev/null || { echo "Business check skipped: claude not found."; exit 0; }
TODAY="$(date +%F)"
claude -p --allowedTools "Read,Write,Edit,Grep,Glob" --permission-mode acceptEdits \
"Business check for $TODAY. Read 1_Projects/News-Radar/reports/$TODAY.md and 1_Projects/innohype/cbam-sales/ec-cbam-watch.md. Follow CLAUDE.md rules (5 mark unverified, 7 five lenses, 9 links, 10 EC CBAM analysis). 
1) Write 1_Projects/innohype/business-warnings.md (replace content): items that affect KVM, V-KVM, Innohype or Partners (CBAM, MRV/GHG, green loan, SME law, EU trade rules, tax, grants, rates). Each item: ⚠️ WARNING (action needed) or ℹ️ INFO; what changed; why it matters; which file or package to update; link; unverified flag. Put 'Update needed' items first. Say which of the 5 lenses is missing. Max 60 lines.
2) For each 'Analysis pending' item in ec-cbam-watch.md, write the analysis in the Impact log of 1_Projects/innohype/cbam-sales/cbam-roadmap.md and update its milestone table.
3) Do not edit anything else, send nothing, add no real data. Final reply: 3 lines max." \
 || echo "Business check failed; radar report is still fine."
echo "Warnings: $VAULT/1_Projects/innohype/business-warnings.md"

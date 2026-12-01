#!/bin/bash
# News Radar: one command for everything.
#   ./run.sh              build today's report and open it
#   ./run.sh serve        open the report with working Useful/Noise buttons
#   ./run.sh doctor       test every source
#   ./run.sh network      only the network watch (associations and people; also part of every run)
#   ./run.sh cbam         only the EC CBAM watch (official Commission news; also part of every run)
#   ./run.sh grants       only the green grants watch (calls, sponsorships for ESG projects; also part of every run)
#   ./run.sh dialogue     only the HCMC business dialogue archive (Q&A from ITPC conferences; also part of every run)
#   ./run.sh test         run the offline tests
#   ./run.sh schedule-install | schedule-remove   7:00 daily run (macOS launchd)
#   ./run.sh warnings     only the KVM/Innohype business check (also part of run and quiet; NO_AI=1 skips it)
#   ./run.sh quiet        build without opening (used by the 7:00 schedule)
set -euo pipefail
cd "$(dirname "$0")"
PY="${RADAR_PYTHON:-$(command -v python3)}"
"$PY" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' || { echo "News Radar needs Python 3.10 or newer."; exit 1; }
# Certificates: macOS python.org builds have none; certifi fixes that without system changes.
"$PY" -c 'import certifi' 2>/dev/null || "$PY" -m pip install --user --quiet certifi || echo "WARN: certifi missing; using system certificates."

case "${1:-run}" in
  run) "$PY" radar.py run --open; scripts/business-check.sh ;;
  quiet) "$PY" radar.py run; scripts/business-check.sh ;;
  warnings) scripts/business-check.sh ;;
  serve) "$PY" radar.py serve ;;
  doctor) "$PY" radar.py doctor ;;
  network) "$PY" radar.py network ;;
  cbam) "$PY" radar.py cbam ;;
  grants) "$PY" radar.py grants ;;
  dialogue) "$PY" radar.py dialogue ;;
  test) "$PY" -m unittest discover -s tests ;;
  schedule-install) scripts/schedule.sh install ;;
  schedule-remove) scripts/schedule.sh remove ;;
  *) sed -n '2,14p' "$0"; exit 1 ;;
esac

#!/bin/bash
# Install or remove the 7:00 daily run as a macOS launchd agent.
# If the Mac is asleep at 7:00, launchd runs the job when it wakes.
set -euo pipefail
LABEL="com.jane.newsradar"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
DIR="$(cd "$(dirname "$0")/.." && pwd)"
# macOS blocks background jobs from reading ~/Documents unless the program has access.
# The job calls Python directly, so only Python needs it: System Settings > Privacy & Security
# > Full Disk Access > + the file printed below.
PY="$(python3 -c 'import os,sys; print(os.path.realpath(sys.executable))')"

case "${1:-}" in
  install)
    mkdir -p "$HOME/Library/LaunchAgents" "$DIR/data"
    cat > "$PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key><array><string>$PY</string><string>$DIR/radar.py</string><string>run</string></array>
  <key>StartCalendarInterval</key><dict><key>Hour</key><integer>7</integer><key>Minute</key><integer>0</integer></dict>
  <key>EnvironmentVariables</key><dict><key>PATH</key><string>$HOME/.local/bin:/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin</string></dict>
  <key>StandardOutPath</key><string>$DIR/data/schedule.log</string>
  <key>StandardErrorPath</key><string>$DIR/data/schedule.log</string>
</dict></plist>
EOF
    launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
    launchctl bootstrap "gui/$(id -u)" "$PLIST"
    echo "Installed: News Radar runs every day at 7:00. Log: $DIR/data/schedule.log"
    echo "If the log says 'Operation not permitted', give Full Disk Access to: $PY"
    ;;
  remove)
    launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
    rm -f "$PLIST"
    echo "Removed the 7:00 schedule."
    ;;
  *) echo "usage: schedule.sh install|remove"; exit 1 ;;
esac

#!/usr/bin/env bash
# ============================================================================
#  install-autostart.command  -  keep the scanner running forever on macOS via
#  launchd: starts at login and restarts itself if it crashes or the Mac reboots.
#  Data + logs go to ~/Library/Application Support/FXStreakScanner (survives updates).
# ============================================================================
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/.." && pwd)"
PY="$(command -v python3 || echo /usr/bin/python3)"
LABEL="com.fxstreak.scanner"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
DATA="$HOME/Library/Application Support/FXStreakScanner"

mkdir -p "$HOME/Library/LaunchAgents" "$DATA"
cat > "$PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<plist version="1.0"><dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key><array>
    <string>/bin/bash</string>
    <string>-lc</string>
    <string>"$PY" "$ROOT/app/selfupdate.py" || true; exec "$PY" "$ROOT/app/server.py"</string>
  </array>
  <key>EnvironmentVariables</key><dict>
    <key>FXS_DATA_DIR</key><string>$DATA</string>
  </dict>
  <key>WorkingDirectory</key><string>$ROOT</string>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>StandardOutPath</key><string>$DATA/scanner.log</string>
  <key>StandardErrorPath</key><string>$DATA/scanner.log</string>
</dict></plist>
EOF

launchctl unload "$PLIST" 2>/dev/null || true
launchctl load "$PLIST"
echo "[autostart] Installed and started."
echo "[autostart] Data + logs: $DATA"
echo "[autostart] Dashboard:   http://localhost:8777"
echo "[autostart] To stop:     run uninstall-autostart.command"
read -n1 -r -p "Press any key to close..."; echo

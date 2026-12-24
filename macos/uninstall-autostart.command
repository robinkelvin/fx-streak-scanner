#!/usr/bin/env bash
# ============================================================================
#  uninstall-autostart.command  -  stop and remove the launchd auto-start agent.
#  Your data in ~/Library/Application Support/FXStreakScanner is kept.
# ============================================================================
LABEL="com.fxstreak.scanner"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
launchctl unload "$PLIST" 2>/dev/null || true
rm -f "$PLIST"
echo "[autostart] Removed. Data kept at ~/Library/Application Support/FXStreakScanner"
read -n1 -r -p "Press any key to close..."; echo

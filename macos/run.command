#!/usr/bin/env bash
# ============================================================================
#  run.command  -  FX Streak Scanner launcher for macOS.
#  Double-click in Finder, or run from Terminal. Ctrl-C (or close window) stops.
#  Portable: your settings live in ../data next to the app.
# ============================================================================
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/.." && pwd)"

PY="$(command -v python3 || true)"
if [ -z "$PY" ]; then
  echo "python3 was not found on this Mac."
  echo "Install it with:  xcode-select --install     (or:  brew install python)"
  read -n1 -r -p "Press any key to close..."; echo; exit 1
fi

# check GitHub for a newer version and apply it BEFORE the server starts
# (best-effort: offline/failure just runs the current version; honors auto_update in config)
"$PY" "$ROOT/app/selfupdate.py" || true

# open the dashboard a moment after the server comes up
( sleep 2; open "http://localhost:8777" ) >/dev/null 2>&1 &

echo "Starting FX Streak Scanner (v$(cat "$ROOT/app/version.txt"))..."
echo "Leave this window open. Ctrl-C to stop."
exec "$PY" "$ROOT/app/server.py"

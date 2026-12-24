#!/usr/bin/env bash
# ============================================================================
#  update.command  -  update the app IN PLACE on macOS. Only code (app/) changes;
#  your data/ (config + results) is never touched.
#
#  * If this folder is a git clone -> it just runs `git pull` (recommended).
#  * Otherwise it downloads the latest app zip from the GitHub release, or you
#    can pass a downloaded zip:   ./update.command ~/Downloads/fx-...-app.zip
# ============================================================================
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/.." && pwd)"
SRC="${1:-}"

# ---- EDIT once the GitHub repo is live (done automatically by setup) --------
RELEASE_URL="https://github.com/robinkelvin/fx-streak-scanner/releases/latest/download/fx-streak-scanner-app.zip"
# -----------------------------------------------------------------------------

if [ -d "$ROOT/.git" ]; then
  echo "[update] git clone detected — pulling latest..."
  git -C "$ROOT" pull --ff-only
  echo "[update] Done. Your data/ was untouched."
  read -n1 -r -p "Press any key to close..."; echo; exit 0
fi

TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
if [ -z "$SRC" ]; then
  echo "[update] Downloading latest from: $RELEASE_URL"
  curl -fL "$RELEASE_URL" -o "$TMP/app.zip" || { echo "[update] download failed"; exit 1; }
  SRC="$TMP/app.zip"
fi
[ -f "$SRC" ] || { echo "[update] zip not found: $SRC"; exit 1; }

unzip -q "$SRC" -d "$TMP/x"
NEWAPP="$TMP/x/app"; [ -f "$NEWAPP/server.py" ] || NEWAPP="$TMP/x"
[ -f "$NEWAPP/server.py" ] || { echo "[update] app/server.py not found in archive"; exit 1; }

echo "[update] backing up current app -> app.bak"
rm -rf "$ROOT/app.bak"; [ -d "$ROOT/app" ] && mv "$ROOT/app" "$ROOT/app.bak"
mv "$NEWAPP" "$ROOT/app"
echo "[update] Done — now on v$(cat "$ROOT/app/version.txt"). Settings preserved; old code in app.bak."
read -n1 -r -p "Press any key to close..."; echo

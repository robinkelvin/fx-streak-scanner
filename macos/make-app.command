#!/usr/bin/env bash
# ============================================================================
#  make-app.command  -  build a double-clickable "FX Streak Scanner.app" that
#  launches the scanner in the background (no Terminal window) and opens the
#  dashboard. Output: dist/FX Streak Scanner.app
#  Note: the app points at THIS folder's location. If you move the folder,
#  re-run this to rebuild the app.
# ============================================================================
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/.." && pwd)"
VER="$(cat "$ROOT/app/version.txt")"
APP="$ROOT/dist/FX Streak Scanner.app"

mkdir -p "$ROOT/dist"
rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS"

cat > "$APP/Contents/Info.plist" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<plist version="1.0"><dict>
  <key>CFBundleName</key><string>FX Streak Scanner</string>
  <key>CFBundleDisplayName</key><string>FX Streak Scanner</string>
  <key>CFBundleIdentifier</key><string>com.fxstreak.scanner</string>
  <key>CFBundleVersion</key><string>$VER</string>
  <key>CFBundleShortVersionString</key><string>$VER</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleExecutable</key><string>launch</string>
  <key>LSUIElement</key><true/>
</dict></plist>
EOF

cat > "$APP/Contents/MacOS/launch" <<EOF
#!/usr/bin/env bash
ROOT="$ROOT"
PY="\$(command -v python3 || echo /usr/bin/python3)"
"\$PY" "\$ROOT/app/selfupdate.py" || true
( sleep 2; open "http://localhost:8777" ) >/dev/null 2>&1 &
exec "\$PY" "\$ROOT/app/server.py"
EOF
chmod +x "$APP/Contents/MacOS/launch"

echo "[app] Built: $APP"
echo "[app] Double-click it (or drag to /Applications). It runs hidden in the"
echo "[app] background; quit it from Activity Monitor (look for 'python3')."
read -n1 -r -p "Press any key to close..."; echo

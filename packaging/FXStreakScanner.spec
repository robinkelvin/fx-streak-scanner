# -*- mode: python ; coding: utf-8 -*-
#
# PyInstaller spec for the FX Streak Scanner native desktop app.
# Builds a frozen app that opens the dashboard in a native window (pywebview):
#   * Windows -> dist/FXStreakScanner/FXStreakScanner.exe   (Inno wraps this into the installer)
#   * macOS   -> dist/FX Streak Scanner.app
#
# Run from the REPO ROOT so the relative data paths resolve:
#   pyinstaller --noconfirm packaging/FXStreakScanner.spec

import os
import sys
from PyInstaller.utils.hooks import collect_all

# Paths in a .spec resolve relative to the spec file, so anchor to the repo root
# (the parent of this packaging/ folder) and make everything absolute.
ROOT = os.path.abspath(os.path.join(SPECPATH, os.pardir))
APP = os.path.join(ROOT, "app")


def _version():
    try:
        with open(os.path.join(APP, "version.txt")) as f:
            return f.read().strip()
    except Exception:
        return "0.0.0"


VERSION = _version()

# Shipped code files that paths.py reads from the bundle root (APP_DIR == _MEIPASS).
datas = [
    (os.path.join(APP, "dashboard.html"), "."),
    (os.path.join(APP, "config.default.json"), "."),
    (os.path.join(APP, "version.txt"), "."),
]
binaries = []
hiddenimports = ["scanner", "indicators", "server", "paths", "selfupdate", "netssl", "certifi"]

# Pull in pywebview + its platform backends, and certifi's CA bundle (so the
# frozen app can verify TLS — the system CA store isn't available when frozen).
for _pkg in ("webview", "certifi"):
    _d, _b, _h = collect_all(_pkg)
    datas += _d
    binaries += _b
    hiddenimports += _h

if sys.platform.startswith("win"):
    # EdgeChromium (WebView2) backend uses pythonnet / clr.
    hiddenimports += ["clr", "webview.platforms.edgechromium", "webview.platforms.winforms"]
    for _pkg in ("clr_loader", "pythonnet"):
        try:
            _d, _b, _h = collect_all(_pkg)
            datas += _d
            binaries += _b
            hiddenimports += _h
        except Exception:
            pass
elif sys.platform == "darwin":
    hiddenimports += ["webview.platforms.cocoa"]

a = Analysis(
    [os.path.join(APP, "desktop.py")],
    pathex=[APP],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="FXStreakScanner",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="FXStreakScanner",
)

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name="FX Streak Scanner.app",
        icon=None,
        bundle_identifier="com.fxstreak.scanner",
        version=VERSION,
        info_plist={
            "CFBundleName": "FX Streak Scanner",
            "CFBundleDisplayName": "FX Streak Scanner",
            "CFBundleShortVersionString": VERSION,
            "CFBundleVersion": VERSION,
            "NSHighResolutionCapable": True,
            "LSApplicationCategoryType": "public.app-category.finance",
        },
    )

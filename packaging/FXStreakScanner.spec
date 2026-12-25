# -*- mode: python ; coding: utf-8 -*-
# Builds the desktop app with PyInstaller. Run it from the top folder:
#
#   pip install --require-hashes -r packaging/requirements-macos.txt      (or -windows)
#   pyinstaller --noconfirm packaging/FXStreakScanner.spec
#
#   Windows -> dist/FXStreakScanner/FXStreakScanner.exe      (windows/installer.iss makes the setup file)
#   macOS   -> dist/FX Streak Scanner.app
#
# What pywebview and certifi need besides their code is added by the hooks they come with.

import os
import sys

APP = os.path.join(SPECPATH, os.pardir, "app")
NAME = "FX Streak Scanner"
with open(os.path.join(APP, "version.txt"), encoding="utf-8") as f:
    VERSION = f.read().strip()

a = Analysis(
    [os.path.join(APP, "desktop.py")],
    pathex=[APP],
    datas=[(os.path.join(APP, "ui"), "ui"),                     # paths.py looks for these next to the code
           (os.path.join(APP, "config.default.json"), "."),
           (os.path.join(APP, "version.txt"), ".")],
    excludes=["tkinter", "unittest", "pydoc", "doctest", "pdb", "sqlite3", "setuptools", "pkg_resources"],
)
exe = EXE(PYZ(a.pure), a.scripts, exclude_binaries=True, name="FXStreakScanner", console=False)
folder = COLLECT(exe, a.binaries, a.datas, name="FXStreakScanner")

if sys.platform == "darwin":
    BUNDLE(
        folder,
        name=NAME + ".app",
        bundle_identifier="com.fxstreak.scanner",
        version=VERSION,
        info_plist={
            "CFBundleName": NAME,
            "CFBundleDisplayName": NAME,
            "CFBundleVersion": VERSION,
            "NSHighResolutionCapable": True,
            "LSApplicationCategoryType": "public.app-category.finance",
        },
    )

#!/usr/bin/env python3
"""
Central path resolver so code and user-data stay cleanly separated.

  app/   -> code (engine, scanner, server, ui)        == REPLACED on update
  data/  -> config, settings, journal, price cache            == NEVER touched by update

Where "data" lives:
  * If the env var FXS_DATA_DIR is set, that wins (the Windows installer points
    it at %LOCALAPPDATA%\\FXStreakScanner so Program Files stays read-only).
  * In the packaged desktop app (PyInstaller "frozen"), a per-user app-data dir
    (e.g. %LOCALAPPDATA% / ~/Library/Application Support).
  * Otherwise it defaults to the "data" folder next to "app" (portable/dev mode).

Code files (ui/, config.default.json, version.txt) live next to this
module in dev, and inside the PyInstaller bundle (sys._MEIPASS) when frozen.
"""

import json
import os
import shutil
import sys
import threading

FROZEN = getattr(sys, "frozen", False)

if FROZEN:
    # PyInstaller unpacks bundled data files to _MEIPASS (onefile) or the exe dir.
    APP_DIR = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(sys.executable)))
else:
    APP_DIR = os.path.dirname(os.path.abspath(__file__))             # .../app


def _default_data_dir():
    env = os.environ.get("FXS_DATA_DIR")
    if env:
        return env
    if FROZEN:
        if sys.platform == "win32":
            base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
        elif sys.platform == "darwin":
            base = os.path.expanduser("~/Library/Application Support")
        else:
            base = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
        return os.path.join(base, "FXStreakScanner")
    return os.path.normpath(os.path.join(APP_DIR, os.pardir, "data"))


DATA_DIR = _default_data_dir()

CONFIG_PATH = os.path.join(DATA_DIR, "config.json")
JOURNAL_PATH = os.path.join(DATA_DIR, "journal.json")
SETTINGS_PATH = os.path.join(DATA_DIR, "settings.json")

# Everything downloaded or worked out from downloads. Safe to delete, the next scan rebuilds it.
PRICES_DIR = os.path.join(DATA_DIR, "prices")
SNAPSHOT_PATH = os.path.join(PRICES_DIR, "scan.json")
CACHE_DIR = os.path.join(PRICES_DIR, "weekly")
INTRADAY_DIR = os.path.join(PRICES_DIR, "4h")          # two years

UI_DIR = os.path.join(APP_DIR, "ui")
DEFAULT_CONFIG_PATH = os.path.join(APP_DIR, "config.default.json")
VERSION_PATH = os.path.join(APP_DIR, "version.txt")


def ensure_config():
    """Make sure data/ exists and holds a config.json. On first run (or after a
    fresh install) the shipped defaults are copied in; an existing user config is
    left exactly as it is, so updates never overwrite the trader's settings."""
    os.makedirs(DATA_DIR, exist_ok=True)
    if not os.path.exists(CONFIG_PATH):
        shutil.copyfile(DEFAULT_CONFIG_PATH, CONFIG_PATH)
    return CONFIG_PATH


def version():
    try:
        with open(VERSION_PATH) as f:
            return f.read().strip()
    except OSError:
        return "0.0.0"


def read_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def write_json(path, obj):
    """Write to a temp file, then swap it in, so a reader never sees half a file."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = f"{path}.{os.getpid()}.{threading.get_ident()}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, separators=(",", ":"))
    os.replace(tmp, path)

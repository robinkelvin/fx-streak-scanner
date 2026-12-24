#!/usr/bin/env python3
"""
Central path resolver so code and user-data stay cleanly separated.

  app/   -> code (scanner, indicators, server, dashboard)  == REPLACED on update
  data/  -> config.json + results.json                      == NEVER touched by update

Where "data" lives:
  * If the env var FXS_DATA_DIR is set, that wins (the Windows installer points
    it at %LOCALAPPDATA%\\FXStreakScanner so Program Files stays read-only).
  * Otherwise it defaults to the "data" folder next to "app" (portable mode).

Because every path is derived from THIS file's location, the app works no matter
what the current working directory is when it is launched.
"""

import os
import shutil

APP_DIR = os.path.dirname(os.path.abspath(__file__))              # .../app
_DEFAULT_DATA = os.path.normpath(os.path.join(APP_DIR, os.pardir, "data"))
DATA_DIR = os.environ.get("FXS_DATA_DIR") or _DEFAULT_DATA

CONFIG_PATH = os.path.join(DATA_DIR, "config.json")
RESULTS_PATH = os.path.join(DATA_DIR, "results.json")
DASHBOARD_PATH = os.path.join(APP_DIR, "dashboard.html")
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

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
import time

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
        return os.path.join(base, "FXStreakScanner")                 # the app's first name: this is where people have their files
    return os.path.normpath(os.path.join(APP_DIR, os.pardir, "data"))


DATA_DIR = _default_data_dir()

CONFIG_PATH = os.path.join(DATA_DIR, "config.json")
JOURNAL_PATH = os.path.join(DATA_DIR, "journal.json")
DRAWINGS_PATH = os.path.join(DATA_DIR, "drawings.json")
SETTINGS_PATH = os.path.join(DATA_DIR, "settings.json")
LOG_PATH = os.path.join(DATA_DIR, "app.log")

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


def tidy():
    """Remove half-written files that a crash or a power cut left behind."""
    for folder in (DATA_DIR, PRICES_DIR, CACHE_DIR, INTRADAY_DIR):
        for name in os.listdir(folder) if os.path.isdir(folder) else ():
            path = os.path.join(folder, name)
            try:
                if name.endswith(".tmp") and time.time() - os.path.getmtime(path) > 3600:
                    os.remove(path)
            except OSError:
                pass                    # still in use: next time


def version():
    try:
        with open(VERSION_PATH, encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return "0.0.0"


_disk = threading.Lock()                # Windows cannot replace a file that another thread is reading


def read_json(path, default, keep=False):
    """Returns default if there is no such file, or nothing of the same type in it. With
    keep, a damaged file is set aside as *.broken, so that it is not written over: it may
    be someone's journal."""
    for wait in (.02, .05, .2, .5, 1, None):
        try:
            with _disk, open(path, encoding="utf-8-sig") as f:          # Notepad likes to add a byte order mark
                text = f.read()
            value = json.loads(text)
            if default is not None and type(value) is not type(default):
                raise ValueError
            return value
        except FileNotFoundError:
            return default
        except (ValueError, RecursionError):
            log(f"{os.path.basename(path)} is damaged")
            if keep:
                os.replace(path, path + ".broken")
            return default
        except OSError:                 # Windows: a virus scanner or another program has it open
            if wait is None:
                raise
            time.sleep(wait)


def write_json(path, obj):
    """Write to a temp file, then swap it in, so a reader never sees half a file."""
    text = json.dumps(obj, separators=(",", ":"), allow_nan=False)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = f"{path}.{os.getpid()}.{threading.get_ident()}.tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(text)
            if not path.startswith(PRICES_DIR):               # prices can be downloaded again, a journal cannot:
                f.flush()                                     # it must be on the disk before the old one goes,
                os.fsync(f.fileno())                          # in case of a power cut
        for wait in (.02, .05, .2, .5, 1, None):
            try:
                with _disk:
                    return os.replace(tmp, path)
            except PermissionError:     # Windows: as above
                if wait is None:
                    raise
                time.sleep(wait)
    except BaseException:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise


def log(text):
    """A short diary for finding out what went wrong. Starts over at 200 KB."""
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')}  {text}"
    try:
        big = os.path.exists(LOG_PATH) and os.path.getsize(LOG_PATH) > 200_000
        with open(LOG_PATH, "w" if big else "a", encoding="utf-8", errors="replace") as f:
            f.write(line + "\n")
        print(line)
    except (OSError, ValueError):       # ValueError: a console that does not know Chinese
        pass

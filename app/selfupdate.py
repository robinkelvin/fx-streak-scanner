#!/usr/bin/env python3
"""
Self-updater — checks the GitHub release for a newer version and, if found,
downloads the code and swaps it in. Pure stdlib, no dependencies.

Design: this runs from the LAUNCHER, *before* the server starts, so the files
being replaced are never in use. A bad release can't brick the app — the new
code is byte-compiled first and the old code is kept in app.bak for rollback.

  python selfupdate.py            # apply an update if one exists (honors auto_update)
  python selfupdate.py --check    # print JSON status only, change nothing

Network is best-effort: any failure (offline, timeout, GitHub down) is caught and
the current version keeps running — startup is never blocked.
"""

import json
import os
import shutil
import ssl
import netssl
import sys
import tempfile
import urllib.request
import zipfile
import py_compile

import paths

REPO_DEFAULT = "robinkelvin/fx-streak-scanner"
API_URL = "https://api.github.com/repos/{repo}/releases/latest"
ASSET_NAME = "fx-streak-scanner-app.zip"


def _cfg():
    try:
        with open(paths.CONFIG_PATH) as f:
            return json.load(f)
    except Exception:
        return {}


def _ver_tuple(s):
    """'v1.2.3' / '1.2.3' -> (1,2,3); tolerant of junk."""
    out = []
    for part in str(s).strip().lstrip("vV").split("."):
        num = ""
        for ch in part:
            if ch.isdigit():
                num += ch
            else:
                break
        out.append(int(num) if num else 0)
    return tuple(out) or (0,)


def _get_latest(repo, timeout=10):
    req = urllib.request.Request(
        API_URL.format(repo=repo),
        headers={"User-Agent": "fx-streak-scanner", "Accept": "application/vnd.github+json"},
    )
    with urllib.request.urlopen(req, timeout=timeout, context=netssl.make_context()) as r:
        data = json.load(r)
    tag = data.get("tag_name", "")
    assets = {a.get("name"): a.get("browser_download_url") for a in data.get("assets", [])}
    return tag, assets


def check(repo=None):
    cfg = _cfg()
    repo = repo or cfg.get("update_repo", REPO_DEFAULT)
    cur = paths.version()
    try:
        tag, assets = _get_latest(repo)
    except Exception as e:
        return {"ok": False, "error": str(e), "current": cur}
    available = bool(tag) and _ver_tuple(tag) > _ver_tuple(cur)
    return {"ok": True, "current": cur, "latest": tag.lstrip("vV"),
            "update_available": available, "repo": repo,
            "asset_url": assets.get(ASSET_NAME), "assets": assets}


def _compiles_clean(folder):
    for root, _dirs, files in os.walk(folder):
        for fn in files:
            if fn.endswith(".py"):
                try:
                    py_compile.compile(os.path.join(root, fn), doraise=True)
                except py_compile.PyCompileError:
                    return False
    return True


def apply(repo=None, log=print):
    info = check(repo)
    if not info.get("ok"):
        log(f"[update] check skipped ({info.get('error')}); running current version.")
        return info
    if not info["update_available"]:
        log(f"[update] already up to date (v{info['current']}).")
        return info
    asset = info.get("asset_url")
    if not asset:
        log("[update] newer release has no app zip; skipping.")
        info["applied"] = False
        return info

    log(f"[update] new version v{info['latest']} found (have v{info['current']}). downloading...")
    tmp = tempfile.mkdtemp(prefix="fxs_up_")
    try:
        zpath = os.path.join(tmp, "app.zip")
        req = urllib.request.Request(asset, headers={"User-Agent": "fx-streak-scanner"})
        with urllib.request.urlopen(req, timeout=60, context=netssl.make_context()) as r, open(zpath, "wb") as f:
            shutil.copyfileobj(r, f)
        dest = os.path.join(tmp, "x")
        base = os.path.realpath(dest)
        with zipfile.ZipFile(zpath) as z:
            for member in z.namelist():                       # reject zip-slip
                target = os.path.realpath(os.path.join(dest, member))
                if target != base and not target.startswith(base + os.sep):
                    raise ValueError(f"unsafe path in archive: {member}")
            z.extractall(dest)

        newapp = os.path.join(tmp, "x", "app")
        if not os.path.exists(os.path.join(newapp, "server.py")):
            newapp = os.path.join(tmp, "x")
        if not os.path.exists(os.path.join(newapp, "server.py")):
            log("[update] archive missing app/server.py; aborting (no change).")
            info["applied"] = False
            return info

        if not _compiles_clean(newapp):
            log("[update] downloaded code failed to compile; aborting (no change).")
            info["applied"] = False
            return info

        appdir = paths.APP_DIR
        bak = os.path.join(os.path.dirname(appdir), "app.bak")
        if os.path.exists(bak):
            shutil.rmtree(bak, ignore_errors=True)
        shutil.move(appdir, bak)
        try:
            shutil.move(newapp, appdir)
        except Exception:
            if not os.path.exists(appdir):       # restore on failed swap
                shutil.move(bak, appdir)
            raise
        log(f"[update] updated to v{info['latest']} (previous version kept in app.bak).")
        info["applied"] = True
        return info
    except Exception as e:
        log(f"[update] failed ({e}); current version kept.")
        info["applied"] = False
        info["error"] = str(e)
        return info
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _download(url, dst, timeout=120):
    req = urllib.request.Request(url, headers={"User-Agent": "fx-streak-scanner"})
    with urllib.request.urlopen(req, timeout=timeout, context=netssl.make_context()) as r, \
            open(dst, "wb") as f:
        shutil.copyfileobj(r, f)


def apply_installer(repo=None):
    """For the PACKAGED desktop app: fetch the platform installer for the latest
    release and launch it (Windows), or open the releases page (macOS/Linux). The
    app should quit after a successful launch so the installer can replace it."""
    info = check(repo)
    if not info.get("ok") or not info.get("update_available"):
        info["launched"] = False
        return info
    latest = info["latest"]
    assets = info.get("assets") or {}
    repo = info.get("repo") or REPO_DEFAULT
    try:
        if sys.platform == "win32":
            name = f"FXStreakScanner-Setup-{latest}.exe"
            url = assets.get(name)
            if not url:
                info["launched"] = False
                info["error"] = f"installer {name} not in release"
                return info
            dst = os.path.join(tempfile.gettempdir(), name)
            _download(url, dst)
            os.startfile(dst)  # noqa: Windows-only — run the installer wizard
            info["launched"] = True
            info["installer"] = dst
        else:
            import webbrowser
            webbrowser.open(f"https://github.com/{repo}/releases/latest")
            info["launched"] = True
            info["opened_page"] = True
        return info
    except Exception as e:  # noqa: BLE001
        info["launched"] = False
        info["error"] = str(e)
        return info


if __name__ == "__main__":
    paths.ensure_config()
    if "--check" in sys.argv:
        print(json.dumps(check()))
        sys.exit(0)
    if not _cfg().get("auto_update", True):
        print("[update] auto_update is off in config; skipping.")
        sys.exit(0)
    apply()

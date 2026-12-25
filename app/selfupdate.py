"""Looks for a newer release on GitHub. Nothing is downloaded or changed until the user
clicks "Update": then Windows gets the new installer, macOS the download page."""

import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
import urllib.request
import webbrowser

import netssl
import paths
import scanner

LATEST = "https://api.github.com/repos/{repo}/releases/latest"
PAGE = "https://github.com/{repo}/releases/latest"
FILES = "https://github.com/{owner}/"                    # any repository of the same owner: older settings have this one's first name, fx-streak-scanner
SETUP = "KKBlue-Setup-{version}.exe"
BIGGEST = 200_000_000                                   # bytes


def _open(url, timeout):
    req = urllib.request.Request(url, headers={"User-Agent": "KKBlue"})
    return urllib.request.urlopen(req, timeout=timeout, context=netssl.make_context())


def _numbers(version):
    return tuple(int(x) for x in re.findall(r"\d+", version)[:3])


def _latest():
    """(repo, release) or (repo, None) if there is nothing newer, or the user turned updates off."""
    cfg = scanner.load_config()
    if not cfg["auto_update"]:
        return cfg["update_repo"], None
    with _open(LATEST.format(repo=cfg["update_repo"]), 10) as r:
        release = json.load(r)
    newer = _numbers(release["tag_name"]) > _numbers(paths.version())
    return cfg["update_repo"], release if newer else None


def check():
    _, release = _latest()
    return {"ok": True, "current": paths.version(), "update_available": bool(release),
            "latest": release["tag_name"].lstrip("v") if release else paths.version()}


def install():
    repo, release = _latest()
    if not release:
        raise ValueError("already up to date")
    if sys.platform != "win32":
        return {"ok": webbrowser.open(PAGE.format(repo=repo)), "quit": False}
    os.startfile(download(repo, release))
    return {"ok": True, "quit": True}


def download(repo, release):
    """Fetch the installer into a new private folder. It must come from the same owner on
    GitHub and have the size and the SHA-256 checksum that GitHub lists for it."""
    name = SETUP.format(version=release["tag_name"].lstrip("v"))
    asset = next((a for a in release["assets"] if a["name"] == name), None)
    if not asset:
        raise ValueError(f"the release has no {name}")
    want = re.fullmatch(r"sha256:([0-9a-f]{64})", asset.get("digest") or "")
    if not want or not asset["browser_download_url"].startswith(FILES.format(owner=repo.split("/")[0])) or not 0 < asset["size"] < BIGGEST:
        raise ValueError("the release does not look right")
    folder = tempfile.mkdtemp(prefix="fxs-update-")
    try:
        path, seen, size = os.path.join(folder, name), hashlib.sha256(), 0
        with _open(asset["browser_download_url"], 60) as r, open(path, "wb") as f:
            while size <= asset["size"] and (chunk := r.read(1 << 16)):
                f.write(chunk)
                seen.update(chunk)
                size += len(chunk)
        if size != asset["size"] or seen.hexdigest() != want[1]:
            raise ValueError("the download is damaged")
        return path
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        raise

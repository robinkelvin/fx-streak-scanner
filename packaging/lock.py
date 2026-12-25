#!/usr/bin/env python3
"""Writes requirements-windows.txt and requirements-macos.txt: every package the build uses,
with its exact version and the checksums PyPI lists. pip then refuses anything else.
To update a package, change its version here and run:  python3 packaging/lock.py"""

import json
import os
import urllib.request

BOTH = """altgraph 0.17.5
bottle 0.13.5
certifi 2026.11.20
packaging 26.4
proxy_tools 0.1.0
pyinstaller 6.22.3
pyinstaller-hooks-contrib 2026.11
pywebview 6.2.1
setuptools 84.2.1
typing_extensions 4.16.0"""
SYSTEMS = {
    "windows": ("win_amd64", """cffi 2.1.1
clr_loader 0.3.1
pefile 2024.8.26
pycparser 3.12
pythonnet 3.2.1
pywin32-ctypes 0.2.3"""),
    "macos": ("macosx", """macholib 1.16.4
pyobjc-core 13.1
pyobjc-framework-Cocoa 13.1
pyobjc-framework-Quartz 13.1
pyobjc-framework-Security 13.1
pyobjc-framework-UniformTypeIdentifiers 13.1
pyobjc-framework-WebKit 13.1"""),
}


def fits(filename, system):
    """Can Python 3.14 on this system install the file?  name-version-python-abi-platform.whl"""
    if not filename.endswith(".whl"):
        return False
    python, abi, platform = filename[:-4].split("-")[-3:]
    return ("cp314" in python.split(".") and abi in ("cp314", "none") or "py3" in python.split(".") or abi == "abi3") \
        and (platform == "any" or system in platform)


def checksums(name, version, system):
    with urllib.request.urlopen(f"https://pypi.org/pypi/{name}/{version}/json", timeout=30) as r:
        files = json.load(r)["urls"]
    chosen = [f for f in files if fits(f["filename"], system)] or [f for f in files if f["packagetype"] == "sdist"]
    return sorted(f["digests"]["sha256"] for f in chosen)


if __name__ == "__main__":
    for name, (system, extra) in SYSTEMS.items():
        lines = ["# Made by packaging/lock.py, for Python 3.14"]
        for package, version in sorted(line.split() for line in f"{BOTH}\n{extra}".splitlines()):
            sums = checksums(package, version, system)
            assert sums, f"{package} {version} has no file for {name}"
            lines.append(f"{package}=={version}" + "".join(f" \\\n    --hash=sha256:{s}" for s in sums))
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), f"requirements-{name}.txt")
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(lines) + "\n")
        print(path, len(lines) - 1, "packages")

"""Installs and starts what users download, and looks at it from the outside: does the window open and fill, how
long does it take, how much memory and processor time does it use, who can talk to it, does it close at once?

    python tests/app_test.py            after building (see packaging/KKBlue.spec); about a minute"""

import glob
import http.client
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import traceback

from common import DATA, ROOT, WEB, Yahoo, helpers, memory, programs
import paths
import scanner
import window_test as window

WINDOWS, CI = sys.platform == "win32", bool(os.environ.get("CI"))
TITLE, VERSION = "KKBlue", paths.version()
check, failed = window.check, window.failed


# ---------------------------------------------------------------- looking at another program

if WINDOWS:
    import ctypes
    from ctypes import wintypes
    user, kernel = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")
    kernel.OpenProcess.restype = wintypes.HANDLE
    user.SetProcessDPIAware()

    def windows(pid):
        """[(handle, title, (left, top, right, bottom))] of the visible windows"""
        found = []

        @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        def look(h, _):
            owner, r, text = wintypes.DWORD(), wintypes.RECT(), ctypes.create_unicode_buffer(200)
            user.GetWindowThreadProcessId(h, ctypes.byref(owner))
            if owner.value == pid and user.IsWindowVisible(h):
                user.GetWindowTextW(h, text, 200), user.GetWindowRect(h, ctypes.byref(r))
                found.append((h, text.value, (r.left, r.top, r.right, r.bottom)))
            return True
        user.EnumWindows(look, 0)
        return found

    def ask_to_close(pid):
        for h, *_ in windows(pid):
            user.PostMessageW(wintypes.HWND(h), 0x10, 0, 0)                       # WM_CLOSE, as the X does

    def seconds(pids):
        total = 0
        for pid in pids:
            t = [wintypes.FILETIME() for _ in range(4)]
            h = wintypes.HANDLE(kernel.OpenProcess(0x1000, False, pid))
            if kernel.GetProcessTimes(h, *map(ctypes.byref, t)):
                total += sum((x.dwHighDateTime << 32) + x.dwLowDateTime for x in t[2:]) / 1e7
            kernel.CloseHandle(h)
        return total

    def listening(pid):
        out = subprocess.run(["netstat", "-ano", "-p", "tcp"], capture_output=True, text=True).stdout
        return re.findall(rf"TCP\s+(\S+):(\d+)\s+0\.0\.0\.0:0\s+\S+\s+{pid}\b", out)
else:
    import AppKit
    import Quartz

    def windows(pid):
        seen = Quartz.CGWindowListCopyWindowInfo(Quartz.kCGWindowListOptionOnScreenOnly, Quartz.kCGNullWindowID)
        return [(w["kCGWindowNumber"], w.get("kCGWindowName"), tuple(int(w["kCGWindowBounds"][k]) for k in ("X", "Y", "Width", "Height")))
                for w in seen if w["kCGWindowOwnerPID"] == pid and w["kCGWindowLayer"] == 0 and w["kCGWindowBounds"]["Height"] > 200]

    def ask_to_close(pid):
        AppKit.NSRunningApplication.runningApplicationWithProcessIdentifier_(pid).terminate()      # as Command+Q does

    def seconds(pids):
        out = subprocess.run(["ps", "-o", "time=", "-p", ",".join(map(str, pids))], capture_output=True, text=True).stdout.split()
        return sum(sum(float(x) * 60 ** i for i, x in enumerate(reversed(t.split(":")))) for t in out)

    def listening(pid):
        out = subprocess.run(["lsof", "-nP", "-a", "-p", str(pid), "-iTCP", "-sTCP:LISTEN", "-Fn"], capture_output=True, text=True).stdout
        return re.findall(r"^n(\S+):(\d+)$", out, re.M)


class App:
    """A running copy with its own data folder. Without internet unless online: its proxy is an address where nobody listens."""

    def __init__(self, program, data, online=False):
        self.data = data
        env = {k: v for k, v in os.environ.items() if k != "FXS_DATA_DIR"}
        env |= {"FXS_DATA_DIR": data} if data else {}
        env |= {} if online else {"HTTPS_PROXY": "http://127.0.0.1:9", "https_proxy": "http://127.0.0.1:9"}
        self.log_path = os.path.join(data or home(), "app.log")
        self.skip = os.path.getsize(self.log_path) if os.path.exists(self.log_path) else 0
        self.begun, self.run = time.time(), subprocess.Popen(program if isinstance(program, list) else [program], env=env, cwd=ROOT)

    def log(self):
        try:
            with open(self.log_path, encoding="utf-8") as f:
                f.seek(self.skip)
                return f.read()
        except OSError:
            return ""

    def until(self, what, limit):
        """Seconds since the start until what() is true, or None"""
        while time.time() - self.begun < limit:
            if what():
                return round(time.time() - self.begun, 1)
            if self.run.poll() is not None:
                print(f"        the app ended with {self.run.returncode}")
                return None
            time.sleep(.03)
        return None

    def pids(self):
        return [self.run.pid, *helpers(self.run.pid)]

    def close(self):
        """(whether it was gone at once, together with its helpers; what happened)"""
        mine, start = helpers(self.run.pid), time.time()
        ask_to_close(self.run.pid)
        try:
            code = self.run.wait(20)
        except subprocess.TimeoutExpired:
            self.run.kill()
            return False, "had to be stopped"
        took, end = time.time() - start, time.time() + 5
        while True:
            running = {p: os.path.basename(name) for p, (_, name) in programs().items() if WEB in name}
            left = [name for p, name in running.items() if p in mine]
            if not left or time.time() > end:
                break
            time.sleep(.1)
        return code == 0 and took < 4 and bool(mine) and not left, f"code {code}, {took:.1f} s, {len(left)} of {len(mine)} helpers left {left or ''} ({len(running) - len(left)} of other programs)"


def home():
    return os.path.join(os.environ["LOCALAPPDATA"] if WINDOWS else os.path.expanduser("~/Library/Application Support"), "FXStreakScanner")


def size(folder):
    files = [os.path.join(d, f) for d, _, fs in os.walk(folder) for f in fs]
    return f"{sum(os.path.getsize(f) for f in files if not os.path.islink(f)) / 1e6:.0f} MB in {len(files)} files"


# ---------------------------------------------------------------- the test

SETUP = os.path.join(ROOT, "dist", f"KKBlue-Setup-{VERSION}.exe")
QUIET = ["/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CURRENTUSER"]


def install(folder):
    """Returns the program."""
    if WINDOWS:
        start = time.time()
        code = subprocess.run([SETUP, *QUIET, f"/DIR={folder}"], timeout=120).returncode
        program = os.path.join(folder, "KKBlue.exe")
        check("the installer works", code == 0 and os.path.exists(program) and not os.path.exists(os.path.join(folder, "FXStreakScanner.exe")), f"{os.path.getsize(SETUP) / 1e6:.0f} MB, installed {size(folder)} in {time.time() - start:.0f} s")
        return program
    pack = os.path.join(ROOT, "dist", f"KKBlue-macos-{VERSION}.zip")
    subprocess.run(["ditto", "-x", "-k", pack, folder], check=True)
    app = os.path.join(folder, TITLE + ".app")
    signed = subprocess.run(["codesign", "--verify", "--deep", "--strict", app], capture_output=True, text=True)
    check("the download can be unpacked, and its seal is intact", signed.returncode == 0, f"{os.path.getsize(pack) / 1e6:.0f} MB, unpacked {size(app)}", signed.stderr.strip())
    return os.path.join(app, "Contents", "MacOS", "KKBlue")


def prepared(program):
    """A normal start: yesterday's prices are there."""
    app = App(program, DATA)
    shown = app.until(lambda: windows(app.run.pid), 30)
    ready = app.until(lambda: "page ready" in app.log(), 60)
    check("the window opens and fills", shown and ready, f"window after {shown} s, list and chart after {ready} s", windows(app.run.pid))
    time.sleep(4)
    if WINDOWS:
        print("        colours in the picture:", window.sketch("3-installed"))

    ports = listening(app.run.pid)
    check("it listens on this computer only", ports and {a for a, _ in ports} == {"127.0.0.1"}, ports)
    c = http.client.HTTPConnection("127.0.0.1", int(ports[0][1]), timeout=5)
    c.request("GET", "/api/journal")
    check("other programs get nothing without the key", c.getresponse().status == 403)
    c.close()

    pids = app.pids()
    used, start = seconds(pids), time.time()
    time.sleep(8)
    idle = (seconds(pids) - used) / (time.time() - start) * 100
    check("it is quiet when nothing happens", idle < 5, f"{idle:.1f}% of one processor core, memory: app {memory(pids[0])} MB, web page {memory(*pids[1:])} MB")
    if WINDOWS:
        again = subprocess.run([program], env={**os.environ, "FXS_DATA_DIR": DATA}, timeout=30).returncode
        check("a second start shows the first window", again == 0 and app.run.poll() is None and len(windows(app.run.pid)) >= 1)
    check("it closes at once and leaves nothing running", *app.close())
    check("nothing went wrong meanwhile", "error" not in app.log() and "window:" not in app.log(), app.log().splitlines())
    if WINDOWS:                     # macOS sees to this itself
        first = App(program, DATA)
        first.until(lambda: windows(first.run.pid) and "page ready" in first.log(), 60)
        ask_to_close(first.run.pid)
        time.sleep(.3)
        second = App(program, DATA)
        took = second.until(lambda: windows(second.run.pid) and "page ready" in second.log(), 30)
        check("opening it again while it is still closing works", took and first.run.poll() == 0, f"after {took} s")
        second.close()


def offline(program):
    """The very first start, without internet."""
    data = tempfile.mkdtemp(prefix="fxs-offline-")
    app = App(program, data)
    told = app.until(lambda: "offline" in app.log(), 60)
    app.until(lambda: windows(app.run.pid), 30)              # on a slow computer the window comes later than the message
    time.sleep(1)
    check("without internet it says so and stays open", told and windows(app.run.pid) and app.run.poll() is None and "page error" not in app.log(), f"after {told} s", app.log().splitlines())
    check("and still closes at once", *app.close())
    shutil.rmtree(data, ignore_errors=True)


def online(program):
    """With real prices, to see that the packaged app finds its certificates. On the test machines also in the normal data folder."""
    data = None if CI else tempfile.mkdtemp(prefix="fxs-online-")
    folder = data or home()
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "config.json"), "w", encoding="utf-8") as f:
        json.dump({"pairs": [{"symbol": s + "=X"} for s in ("EURUSD", "GBPJPY", "AUDCAD")]}, f)
    app = App(program, data, online=True)
    app.until(lambda: "page ready" in app.log() or "scan failed" in app.log(), 60)
    log = app.log()
    if "limited" in log or "429" in log:
        print("        Yahoo refuses requests from this machine, so real prices were not tested; the secure connection works")
    else:
        snap = paths.read_json(os.path.join(folder, "prices", "scan.json"), {})
        check("real prices arrive over a secure connection", "page ready" in log and len(snap.get("pairs", [])) == 3,
              [(p["name"], p["price"], p["week"], p["stretch"]) for p in snap.get("pairs", [])], log.splitlines())
    check("and closes at once after that", *app.close())
    if data:
        shutil.rmtree(data, ignore_errors=True)


def uninstall(folder):
    subprocess.run([glob.glob(os.path.join(folder, "unins*.exe"))[0], *QUIET[:3]], timeout=60)
    end = time.time() + 20
    while os.path.exists(folder) and time.time() < end:
        time.sleep(.2)
    return not os.path.exists(folder) and (not CI or os.path.exists(os.path.join(home(), "config.json")))


def only_windows(program, folder):
    """Update, missing WebView2, uninstall"""
    old = os.path.join(folder, "_internal", "left-over.txt")
    with open(old, "w") as f:
        f.write("from an older version")
    app = App(program, DATA)
    app.until(lambda: "page ready" in app.log(), 60)
    app.close()
    install(folder)
    app = App(program, DATA)
    check("an update replaces the old files and works", app.until(lambda: "page ready" in app.log(), 60) and not os.path.exists(old))
    app.close()

    code = ("import sys; sys.path.insert(0, 'app'); import desktop, webbrowser; desktop.has_webview2 = lambda: False; desktop.open_already = lambda: False; "
            "webbrowser.open = lambda url: desktop.paths.log('browser ' + url[:17]); desktop.main()")
    app = App([sys.executable, "-c", code], DATA)
    told = app.until(lambda: windows(app.run.pid) and "browser http://127.0.0.1" in app.log(), 30)
    print("       ", windows(app.run.pid))
    check("without WebView2 it opens in the browser and explains why", told and any(t == TITLE for _, t, _ in windows(app.run.pid)), app.close())

    check("uninstalling removes the program and keeps the trader's files", uninstall(folder), os.listdir(folder) if os.path.exists(folder) else "folder gone")


def shortcuts():
    """The app's shortcuts on the desktop and in the Start menu, under its new or its old name"""
    places = os.path.join(os.environ["USERPROFILE"], "Desktop"), os.path.join(os.environ["APPDATA"], r"Microsoft\Windows\Start Menu\Programs")
    links = [os.path.relpath(p, os.path.dirname(place)) for place in places for p in glob.glob(os.path.join(place, "**", "*.lnk"), recursive=True)]
    return sorted(p for p in links if re.search("KKBlue|FX Streak Scanner", p))


def from_public_version():
    """What people with version 2.0.3 do: they press Update, and their app starts this installer while it is still open.
    That version was called FX Streak Scanner. Uses the normal folders, so only for the test machines."""
    import winreg

    import selfupdate
    selfupdate.SETUP, repo = "FXStreakScanner-Setup-{version}.exe", "robinkelvin/fx-streak-scanner"       # as it was called then
    name = selfupdate.SETUP.format(version="2.0.3")
    public = selfupdate.download(repo, {"tag_name": "v2.0.3", "assets": [{
        "name": name, "size": 12980127, "digest": "sha256:18e811a6c34577711003db983f616a574bc2d0abaf0d6f3580a2186b5e097cbe",
        "browser_download_url": f"https://github.com/{repo}/releases/download/v2.0.3/{name}"}]})
    shutil.rmtree(home())
    subprocess.run([public, *QUIET, "/TASKS=desktopicon,startup"], timeout=120, check=True)
    folder, config = os.path.join(os.environ["LOCALAPPDATA"], "Programs", "FXStreakScanner"), os.path.join(home(), "config.json")
    program, first_name, diary = os.path.join(folder, "KKBlue.exe"), os.path.join(folder, "FXStreakScanner.exe"), os.path.join(tempfile.gettempdir(), "update.log")
    links = shortcuts()
    old = App(first_name, None, online=True)
    old.until(lambda: windows(old.run.pid) and os.path.exists(config), 60)
    print("        open:", [t for _, t, _ in windows(old.run.pid)])
    time.sleep(2)
    with open(config, encoding="utf-8") as f:
        mine = json.load(f)
    with open(config, "w", encoding="utf-8") as f:
        json.dump({**mine, "pairs": mine["pairs"][:3]}, f)

    start = time.time()
    code = subprocess.run([SETUP, *QUIET, f"/LOG={diary}"], timeout=180).returncode
    took, closed = time.time() - start, old.run.poll() is not None
    app = App(program, None, online=True)
    ready = app.until(lambda: "page ready" in app.log() or "scan failed" in app.log(), 60)
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Uninstall") as k:
        entries = [n for n in (winreg.EnumKey(k, i) for i in range(winreg.QueryInfoKey(k)[0])) if "FXSTREAK" in n.upper()]
    pairs = len(paths.read_json(os.path.join(home(), "prices", "scan.json"), {}).get("pairs", []))
    check("updating the public 2.0.3 while it is open works and keeps the settings",
          code == 0 and closed and ready and f"version {VERSION} started" in app.log() and len(entries) == 1 and (pairs == 3 or "limited" in app.log()),
          f"code {code} after {took:.0f} s, old one closed: {closed}, new one ready after {ready} s with {pairs} pairs, {len(entries)} entry to uninstall", app.log().splitlines())
    app.close()
    check("the shortcuts have the new name, and only that", len(links) == 4 and shortcuts() == sorted(p.replace("FX Streak Scanner", "KKBlue") for p in links), links, shortcuts())
    app = App(first_name, None, online=True)
    check("whoever pinned the old name gets the new version", app.until(lambda: "page ready" in app.log() or "scan failed" in app.log(), 60) and f"version {VERSION} started" in app.log())
    app.close()
    check("uninstalling after that leaves nothing but the trader's files", uninstall(folder) and not shortcuts(), os.listdir(folder) if os.path.exists(folder) else "folder gone", shortcuts())
    if failed:
        with open(diary, encoding="utf-8", errors="replace") as f:
            print("        installer:", "        installer: ".join(x for x in f if re.search("clos|use|error|fail|restart|exit|delet", x, re.I)))


if __name__ == "__main__":
    began, place = time.time(), os.path.join(tempfile.mkdtemp(prefix="fxs-app-"), "KK Blue")
    if window.SHOTS:
        os.makedirs(window.SHOTS, exist_ok=True)
    try:
        paths.ensure_config()
        Yahoo()
        scanner.scan()
        exe = install(place)
        for step in (prepared, offline, online):
            step(exe)
        if WINDOWS:
            only_windows(exe, place)
            if CI:
                from_public_version()
    except Exception:  # noqa: BLE001
        traceback.print_exc()
        failed.append("the test itself")
    shutil.rmtree(os.path.dirname(place), ignore_errors=True)
    print(f"\n{'FAILED: ' + ', '.join(failed) if failed else 'all fine'}  ({time.time() - began:.0f} s)")
    sys.exit(bool(failed))

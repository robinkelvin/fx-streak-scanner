"""Shared by all tests: a data folder that is thrown away afterwards, and a pretend Yahoo Finance
with made-up prices. No test needs the internet, and none can touch the trader's own files."""

import atexit
import datetime as dt
import functools
import gzip
import http.client
import http.server
import json
import os
import random
import re
import shutil
import socketserver
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import zlib
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.environ["FXS_DATA_DIR"] = tempfile.mkdtemp(prefix="fxs-test-")
atexit.register(shutil.rmtree, DATA, ignore_errors=True)
sys.path.insert(0, os.path.join(ROOT, "app"))

import market  # noqa: E402
import server  # noqa: E402

FIRST = dt.date(2000, 1, 3)
SHAPES = 12
PUSH = {0: -.006, 1: .006, 2: -.003, 3: .0025, 4: -.0015}      # a trend in the last 8 weeks, per day


@functools.lru_cache(None)
def days(shape, level, today):
    """[(date, open, high, low, close)], a random walk that is the same every time"""
    rnd, price, out = random.Random(shape), level, []
    for i in range((today - FIRST).days + 1):
        day = FIRST + dt.timedelta(i)
        if day.weekday() > 4:
            continue
        drift = PUSH.get(shape, 0) if (today - day).days < 56 else .003 * (level / price - 1)
        o, c = price, price * (1 + drift + rnd.gauss(0, .005))
        wick = o * abs(rnd.gauss(0, .002))
        out.append((day, o, max(o, c) + wick, min(o, c) - wick, c))
        price = c
    return out


def hours(rows, now):
    """24 candles per day, from the open to the low, to the high, to the close. The last one is still forming."""
    out = []
    for day, o, h, l, c in rows:
        midnight = dt.datetime.combine(day, dt.time())
        start = midnight.replace(tzinfo=dt.timezone.utc).timestamp()
        start -= (market.broker(start) - midnight).seconds              # the day begins at 5 pm in New York
        path = [o + (l - o) * i / 8 for i in range(8)] + [l + (h - l) * i / 8 for i in range(8)] + [h + (c - h) * i / 8 for i in range(9)]
        out += [(int(start + i * 3600), a, max(a, b), min(a, b), b) for i, (a, b) in enumerate(zip(path, path[1:]))]
    return [r for r in out if r[0] <= now]


@functools.lru_cache(None)
def reply(shape, level, interval, span, now):
    today = dt.datetime.fromtimestamp(now, dt.timezone.utc).date()
    rows = [r for r in days(shape, level, today) if (today - r[0]).days <= span]
    if interval == "60m":
        rows = hours(rows, now)
    else:
        rows = market.group(rows, market.week_of) if interval == "1wk" else rows
        rows = [(int(dt.datetime.combine(r[0], dt.time(), dt.timezone.utc).timestamp()), *r[1:]) for r in rows]
    quote = {k: [r[i] for r in rows] for i, k in enumerate(("open", "high", "low", "close"), 1)}
    body = {"chart": {"result": [{"timestamp": [r[0] for r in rows], "indicators": {"quote": [quote]}}], "error": None}}
    return gzip.compress(json.dumps(body).encode(), 1)


class Answers(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def setup(self):
        super().setup()
        self.server.connections += 1

    def do_GET(self):
        url = urllib.parse.urlsplit(self.path)
        q, symbol = dict(urllib.parse.parse_qsl(url.query)), urllib.parse.unquote(url.path.split("/")[-1])
        self.server.asked.append((symbol, q["interval"], q.get("range", "all")))
        if symbol in self.server.stuck:
            self.server.stuck.discard(symbol)
            return time.sleep(4)                              # not a word
        mode, code = "broken" if symbol in self.server.unknown else self.server.mode, 200
        body = self.server.reply(symbol, q["interval"], q.get("range"))
        if mode in ("limited", "broken"):
            code, body = {"limited": 429, "broken": 500}[mode], b"no"
        elif mode in ("garbage", "empty", "none", "cut", "holes"):
            body = {"garbage": b"<html>Try later</html>", "cut": body[:len(body) // 2], "none": b'{"chart":{"result":null}}',
                    "empty": b'{"chart":{"result":[{"indicators":{"quote":[{}]}}]}}',
                    "holes": b'{"chart":{"result":[{"timestamp":[1,2],"indicators":{"quote":[{"open":[null,1],"high":[1,null],"low":[1,1],"close":[1,1]}]}}]}}'}[mode]
        self.send_response(code)
        if body[:2] == b"\x1f\x8b":
            self.send_header("Content-Encoding", "gzip")
        self.send_header("Content-Length", str(len(body) * (3 if mode == "short" else 1)))
        self.end_headers()
        self.wfile.write(body)
        if mode in ("hangup", "short"):                       # hangs up without having said so
            self.close_connection = True

    def log_message(self, *args):
        pass


class Yahoo(socketserver.ThreadingTCPServer):                    # not http.server's: that one looks up the computer's name, 37 s on GitHub's Macs
    """mode: "ok", or how to misbehave (see Answers). unknown: symbols that never work. stuck: symbols
    whose next request gets no answer. asked: every request so far. connections: how many were opened."""
    daemon_threads, request_queue_size = True, 64

    def __init__(self, now=None):
        super().__init__(("127.0.0.1", 0), Answers)
        self.mode, self.unknown, self.stuck, self.asked, self.connections = "ok", set(), set(), [], 0
        self.now = int((now or dt.datetime.now(dt.timezone.utc)).timestamp())
        threading.Thread(target=self.serve_forever, daemon=True).start()
        self.plug_in()

    def plug_in(self):
        market._connect = lambda: http.client.HTTPConnection("127.0.0.1", self.server_address[1], timeout=market.PATIENCE)
        market._quiet_until = 0
        self.unplug()

    def reply(self, symbol, interval, span):
        return reply(zlib.crc32(symbol.encode()) % SHAPES, 150 if symbol[3:6] == "JPY" else 1.1, interval,
                     {"5d": 7, "1mo": 31, "3mo": 92, "1y": 366, "730d": 729}.get(span, 99999), self.now)

    def unplug(self):
        while market._idle:
            market._idle.pop()[0].close()

    def stop(self):
        self.unplug(), self.shutdown(), self.server_close()

    def handle_error(self, request, client_address):
        pass                                                  # the app hung up, as some tests want it to


# ---------------------------------------------------------------- the app's own server

@functools.lru_cache(None)
def site():
    """The port of the app's server, started as the app does it, but without the regular scans."""
    with mock.patch.object(server, "scan_loop"):
        return server.start_background()


def call(method, path, body=None, headers=None):
    """Ask the server something, as the app's window would unless other headers are given.
    Returns (status, headers, body)."""
    c = http.client.HTTPConnection("127.0.0.1", site(), timeout=10)
    try:
        c.request(method, path, body if body is None or isinstance(body, bytes) else json.dumps(body),
                  {server.KEY_HEADER: server.KEY} if headers is None else headers)
        r = c.getresponse()
        return r.status, r.headers, r.read()
    finally:
        c.close()


WEB = "msedgewebview2.exe" if sys.platform == "win32" else "com.apple.WebKit"


def programs():
    """{number: (number of its parent, name)} of all that run on this computer"""
    if sys.platform != "win32":
        rows = [line.split(None, 2) for line in subprocess.run(["ps", "-axo", "pid=,ppid=,comm="], capture_output=True, text=True).stdout.splitlines()]
        return {int(r[0]): (int(r[1]), r[2]) for r in rows if len(r) == 3}
    from ctypes import Structure, WinDLL, byref, c_size_t, c_wchar, sizeof, wintypes as w

    class Entry(Structure):
        _fields_ = [("size", w.DWORD), ("used", w.DWORD), ("pid", w.DWORD), ("heap", c_size_t), ("module", w.DWORD), ("threads", w.DWORD),
                    ("parent", w.DWORD), ("priority", w.LONG), ("flags", w.DWORD), ("name", c_wchar * 260)]
    kernel, entry, found = WinDLL("kernel32"), Entry(size=sizeof(Entry)), {}
    kernel.CreateToolhelp32Snapshot.restype = w.HANDLE
    handle = w.HANDLE(kernel.CreateToolhelp32Snapshot(2, 0))
    more = kernel.Process32FirstW(handle, byref(entry))
    while more:
        found[entry.pid] = (entry.parent, entry.name)
        more = kernel.Process32NextW(handle, byref(entry))
    kernel.CloseHandle(handle)
    return found


def helpers(pid):
    """The programs that draw this program's page. Other programs have a page inside too, and theirs do not count."""
    if sys.platform == "win32":
        everything, mine = programs(), [pid]
        for p in mine:                                        # grows meanwhile: children of children
            mine += [c for c, (parent, name) in everything.items() if parent == p and name == WEB and c not in mine]
        return mine[1:]
    out = subprocess.run(["launchctl", "print", f"pid/{pid}"], capture_output=True, text=True).stdout
    return [int(p) for p in re.findall(rf"^\s+(\d+)\s+\S+\s+{re.escape(WEB)}\.", out, re.M) if int(p)]


def memory(*pids):
    """MB in use"""
    if sys.platform == "win32":                               # "python.exe","1234","Console","1","12,345 K"
        rows = [line.split('","') for line in subprocess.run(["tasklist", "/fo", "csv", "/nh"], capture_output=True, text=True).stdout.splitlines()]
        return sum(int(re.sub(r"\D", "", r[4])) for r in rows if len(r) == 5 and int(r[1]) in pids) // 1024
    return sum(map(int, subprocess.run(["ps", "-o", "rss=", "-p", ",".join(map(str, pids))], capture_output=True, text=True).stdout.split())) // 1024

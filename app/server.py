#!/usr/bin/env python3
"""Local web server: serves the UI and a small JSON API on 127.0.0.1 only.

  GET  /api/snapshot         latest scan + evidence
  GET  /api/bars             candles for one pair: symbol, frame (W, D, 4H), live=1 for the latest price
  GET  /api/status           scan progress
  GET  /api/journal          saved plans
  GET  /api/drawings         lines drawn on the charts, per pair
  GET  /api/settings         account size, risk, language
  GET  /api/update-check     is there a newer release?
  POST /api/scan             start a scan (returns at once; poll status)
  POST /api/journal          add | close | delete
  POST /api/drawings         replace the drawings of one pair
  POST /api/settings         save settings
  POST /api/log              a line for app.log: errors in the page, and when it was ready
  POST /api/update-apply     download and open the new installer

Every /api request must carry the key that was made up when the app started. Only the app's
own window gets it, so no web page, other program or other user of this computer can ask.
"""

import datetime as dt
import hmac
import http.server
import json
import os
import re
import secrets
import socketserver
import sys
import threading
import time
import urllib.parse

import chart
import drawings
import journal
import paths
import scanner

KEY, KEY_HEADER = secrets.token_urlsafe(24), "X-FXS-Key"
ALLOWED_HOSTS = {"127.0.0.1", "localhost"}            # anything else is DNS rebinding
MAX_BODY = 20_000
TYPES = {".html": "text/html", ".css": "text/css", ".js": "text/javascript"}
PAGE = {"/" + name: name for name in os.listdir(paths.UI_DIR) if os.path.splitext(name)[1] in TYPES} | {"/": "index.html"}
HEADERS = {
    "Cache-Control": "no-store",
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
                               "connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
}

state = {"scanning": False, "done": 0, "total": 0, "error": None}
_lock, _settings_lock = threading.Lock(), threading.Lock()


class NotFound(Exception):
    pass


# ---------------------------------------------------------------- scanning

def run_scan():
    with _lock:
        if state["scanning"]:
            return
        state.update(scanning=True, done=0, total=0, error=None)
    start = time.monotonic()
    try:
        out = scanner.scan(lambda done, total: state.update(done=done, total=total))
        paths.log(f"scanned {len(out['pairs'])} pairs in {time.monotonic() - start:.1f} s")
    except Exception as e:  # noqa: BLE001
        state["error"] = str(e)[:300]
        paths.log(f"scan failed: {e!r}")
    finally:
        state["scanning"] = False


def start_scan():
    threading.Thread(target=run_scan, daemon=True).start()


def scan_loop(max_age_hours):
    """Checks every minute, so a laptop waking from sleep catches up quickly. After a
    failure it waits 10 minutes, or one if there was simply no internet."""
    not_before = 0
    while True:
        try:
            snap = paths.read_json(paths.SNAPSHOT_PATH, None)
            if scanner.is_due(snap, dt.datetime.now(dt.timezone.utc), max_age_hours) and time.monotonic() >= not_before:
                run_scan()
                not_before = time.monotonic() + {None: 0, "offline": 50}.get(state["error"], 600)
        except Exception as e:  # noqa: BLE001 - this thread must never die, or prices stop updating
            paths.log(f"scan loop: {e!r}")
        time.sleep(60)


# ---------------------------------------------------------------- the API

def status():
    snap = paths.SNAPSHOT_PATH
    return {**state, "stamp": os.path.getmtime(snap) if os.path.exists(snap) else 0}


SETTINGS = {                                          # name: (default, does this make sense?)
    "lang": ("en", lambda v: v in ("en", "zh")),
    "balance": (10000, lambda v: type(v) in (int, float) and 1 <= v <= 1e12),
    "currency": ("USD", lambda v: type(v) is str and re.fullmatch("[A-Z]{3}", v)),
    "risk": (1, lambda v: type(v) in (int, float) and 0.01 <= v <= 100),
    "magnet": (True, lambda v: type(v) is bool),
}


def settings(new=None):
    """The user's settings, after taking over what makes sense in new."""
    with _settings_lock:
        s = {k: default for k, (default, _) in SETTINGS.items()}
        for source in (paths.read_json(paths.SETTINGS_PATH, {}, keep=True), new or {}):
            s.update({k: v for k, v in source.items() if k in SETTINGS and SETTINGS[k][1](v)})
        if new is not None:
            paths.write_json(paths.SETTINGS_PATH, s)
    return s


def journal_action(body):
    act = body.get("action")
    if act == "add":
        journal.add({**body, "symbol": known(body["symbol"])})
    elif act == "close":
        journal.close(str(body["id"]), float(body["price"]))
    elif act == "delete":
        journal.delete(str(body["id"]))
    else:
        raise ValueError("unknown action")
    return journal.load()


def known(symbol):
    """Only pairs from the user's own list are ever looked up or stored."""
    if symbol not in {p["symbol"] for p in scanner.load_config()["pairs"]}:
        raise NotFound("unknown pair")
    return symbol


def save_drawings(body):
    drawings.save(known(body["symbol"]), body["items"])
    return {"ok": True}


def note(body):
    text = str(body["text"]).replace(KEY, "...")[:300]            # an error message may contain the page's address
    paths.log("page " + " ".join("".join(c if c.isprintable() else " " for c in text).split()))
    return {"ok": True}


def bars(query):
    q = {k: v[0] for k, v in urllib.parse.parse_qs(query).items()}
    if q.get("frame") not in chart.FRAMES:
        raise NotFound("unknown timeframe")
    return chart.candles(known(q.get("symbol")), q["frame"], q.get("live") == "1")


def update(fn):
    try:
        import selfupdate
        out = getattr(selfupdate, fn)()
    except Exception as e:  # noqa: BLE001
        paths.log(f"update {fn}: {e!r}")
        return {"ok": False, "error": str(e), "current": paths.version()}
    if out.get("quit"):                               # the installer replaces our files, so make way
        threading.Timer(1.5, leave).start()
    return out


READ = {
    "/api/snapshot": lambda: paths.read_json(paths.SNAPSHOT_PATH, None),
    "/api/status": status,
    "/api/journal": journal.load,
    "/api/drawings": drawings.load,
    "/api/settings": settings,
    "/api/update-check": lambda: update("check"),
}
WRITE = {
    "/api/scan": lambda body: start_scan() or {"ok": True},
    "/api/journal": journal_action,
    "/api/drawings": save_drawings,
    "/api/settings": settings,
    "/api/log": note,
    "/api/update-apply": lambda body: update("install"),
}


def refuse(constant):
    raise ValueError(f"{constant} is not a number")


class Handler(http.server.BaseHTTPRequestHandler):
    server_version, sys_version = "FXS", ""
    timeout = 30                                      # hang up on connections that go quiet

    def _send(self, code, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        for k, v in HEADERS.items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def _allowed(self):
        return self.headers.get("Host", "").rsplit(":", 1)[0].lower() in ALLOWED_HOSTS \
            and self.headers.get("Sec-Fetch-Site", "none") in ("none", "same-origin") \
            and (not self.path.startswith("/api/") or hmac.compare_digest(self.headers.get(KEY_HEADER, "").encode(), KEY.encode()))

    def _answer(self, work):
        """Our own page gets its answer, everyone else a 403. Nonsense gets a 400, and a
        fault on our side a 500 and a line in the log."""
        try:
            out = work() if self._allowed() else (403, {"error": "forbidden"})
        except NotFound as e:
            out = 404, {"error": str(e)}
        except (ValueError, KeyError, TypeError, AttributeError, RecursionError) as e:
            out = 400, {"error": str(e)}
        except Exception as e:  # noqa: BLE001
            paths.log(f"{self.path.partition('?')[0]}: {e!r}")
            out = 500, {"error": str(e)[:300]}
        try:
            self._send(*out)
        except OSError:
            pass                                      # the window was closed or reloaded meanwhile

    def do_GET(self):
        self._answer(self._get)

    def do_POST(self):
        n = self.headers.get("Content-Length") or "0"
        body = self.rfile.read(int(n)) if re.fullmatch("[0-9]{1,6}", n) and int(n) <= MAX_BODY else None
        self._answer(lambda: self._post(body))

    def _get(self):
        path, _, query = self.path.partition("?")
        if path == "/api/bars":
            return 200, bars(query)
        return (200, READ[path]()) if path in READ else self._static(path)

    def _post(self, body):
        if body is None:
            return 413, {"error": "too large"}
        if self.path not in WRITE:
            raise NotFound("not found")
        return 200, WRITE[self.path](json.loads(body or b"{}", parse_constant=refuse))

    def _static(self, path):
        if path not in PAGE:                          # nothing else on the disk has an address
            raise NotFound("not found")
        with open(os.path.join(paths.UI_DIR, PAGE[path]), "rb") as f:
            return 200, f.read(), TYPES[os.path.splitext(PAGE[path])[1]]

    def log_message(self, *args):
        pass


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = os.name != "nt"     # on Windows this would allow port sharing
    daemon_threads = True
    request_queue_size = 64                   # the page asks for everything at once, and Windows refuses what does not fit

    def handle_error(self, request, client_address):
        error = sys.exc_info()[1]
        if not isinstance(error, OSError):    # the page hung up: that is normal
            paths.log(f"server: {error!r}")


def start_background(preferred_port=None):
    """Start scanning and serving on daemon threads; return the bound port."""
    cfg = scanner.load_config()
    paths.tidy()
    threading.Thread(target=scan_loop, args=(cfg.get("rescan_hours", 6),), daemon=True).start()
    for port in (preferred_port or cfg.get("port", 8777), 0):
        try:
            httpd = Server(("127.0.0.1", port), Handler)
            break
        except OSError:
            continue
    else:
        raise RuntimeError("could not open a local port")
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd.server_address[1]


def leave():
    """Quit at once, even in the middle of a scan, but not while one of the user's own files is being saved."""
    for lock in (_settings_lock, journal.lock, drawings.lock):
        lock.acquire(timeout=3)
    os._exit(0)


def main():
    port = start_background()
    print(f"FX Streak Scanner v{paths.version()} -> http://localhost:{port}/?key={KEY}   (Ctrl-C to stop)")
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        print("\nbye")


if __name__ == "__main__":
    main()

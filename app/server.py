#!/usr/bin/env python3
"""Local web server: serves the UI and a small JSON API on 127.0.0.1 only.

  GET  /api/snapshot         latest scan + evidence
  GET  /api/bars             candles for one pair: symbol, frame (W, D, 4H), live=1 for the latest price
  GET  /api/status           scan progress
  GET  /api/journal          saved plans
  GET  /api/settings         account size, risk, language
  GET  /api/update-check     is there a newer release?
  POST /api/scan             start a scan (returns at once; poll status)
  POST /api/journal          add | close | delete
  POST /api/settings         save settings
  POST /api/update-apply     download and open the new installer
"""

import datetime as dt
import http.server
import json
import os
import socketserver
import threading
import time
import urllib.parse

import chart
import journal
import paths
import scanner

ALLOWED_HOSTS = {"127.0.0.1", "localhost", "::1"}    # anything else is DNS rebinding
GUARD_HEADER = "X-FXS-Local"                          # cross-site pages cannot send this
MAX_BODY = 20_000
TYPES = {".html": "text/html", ".css": "text/css", ".js": "text/javascript"}
DEFAULT_SETTINGS = {"lang": "en", "balance": 10000, "currency": "USD", "risk": 1.0}

state = {"scanning": False, "done": 0, "total": 0, "error": None}
_lock = threading.Lock()


def run_scan():
    with _lock:
        if state["scanning"]:
            return
        state.update(scanning=True, done=0, total=0, error=None)
    try:
        scanner.scan(lambda done, total: state.update(done=done, total=total))
    except Exception as e:  # noqa: BLE001
        state["error"] = str(e)[:300]
        print(f"[scan] failed: {e}")
    finally:
        state["scanning"] = False


def start_scan():
    threading.Thread(target=run_scan, daemon=True).start()


def scan_loop(max_age_hours):
    """Checks every minute, so a laptop waking from sleep catches up quickly."""
    failed_at = 0
    while True:
        snap = paths.read_json(paths.SNAPSHOT_PATH, None)
        now = dt.datetime.now(dt.timezone.utc)
        if scanner.is_due(snap, now, max_age_hours) and time.time() - failed_at > 600:
            run_scan()
            failed_at = time.time() if state["error"] else 0
        time.sleep(60)


def save_settings(new):
    s = {**DEFAULT_SETTINGS, **paths.read_json(paths.SETTINGS_PATH, {})}
    if new.get("lang") in ("en", "zh"):
        s["lang"] = new["lang"]
    if str(new.get("currency", "")).isalpha() and len(new["currency"]) == 3:
        s["currency"] = new["currency"].upper()
    for k, lo, hi in (("balance", 1, 1e12), ("risk", 0.01, 100)):
        if k in new and lo <= float(new[k]) <= hi:
            s[k] = float(new[k])
    paths.write_json(paths.SETTINGS_PATH, s)
    return s


def journal_action(body):
    act = body.get("action")
    if act == "add":
        journal.add(body)
    elif act == "close":
        journal.close(str(body["id"]), float(body["price"]))
    elif act == "delete":
        journal.delete(str(body["id"]))
    else:
        raise ValueError("unknown action")
    return journal.load()


def update(fn):
    try:
        import selfupdate
        return getattr(selfupdate, fn)()
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "error": str(e), "current": paths.version()}


def bars(query):
    """Only pairs from the user's own list are ever looked up."""
    q = {k: v[0] for k, v in urllib.parse.parse_qs(query).items()}
    if q.get("frame") not in chart.FRAMES or \
            q.get("symbol") not in {p["symbol"] for p in scanner.load_config().get("pairs", [])}:
        return None
    return chart.candles(q["symbol"], q["frame"], q.get("live") == "1")


class Handler(http.server.BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    def _allowed(self):
        host = self.headers.get("Host", "").rsplit(":", 1)[0].strip("[]").lower()
        ok = host in ALLOWED_HOSTS and self.headers.get("Sec-Fetch-Site") != "cross-site"
        if ok and self.command == "POST":
            ok = self.headers.get(GUARD_HEADER) == "1"
        if not ok:
            self._send(403, {"error": "forbidden"})
        return ok

    def do_GET(self):
        if not self._allowed():
            return
        path, _, query = self.path.partition("?")
        if path == "/api/snapshot":
            self._send(200, paths.read_json(paths.SNAPSHOT_PATH, None))
        elif path == "/api/bars":
            out = bars(query)
            self._send(200 if out else 404, out or {"error": "unknown pair"})
        elif path == "/api/status":
            snap = paths.SNAPSHOT_PATH
            self._send(200, {**state, "stamp": os.path.getmtime(snap) if os.path.exists(snap) else 0})
        elif path == "/api/journal":
            self._send(200, journal.load())
        elif path == "/api/settings":
            self._send(200, {**DEFAULT_SETTINGS, **paths.read_json(paths.SETTINGS_PATH, {})})
        elif path == "/api/update-check":
            self._send(200, update("check"))
        else:
            self._static(path)

    def _static(self, path):
        name = "index.html" if path == "/" else path.lstrip("/")
        ext = os.path.splitext(name)[1]
        # flat folder: only a bare file name is ever valid
        if name != os.path.basename(name) or ext not in TYPES \
                or not os.path.isfile(os.path.join(paths.UI_DIR, name)):
            return self._send(404, {"error": "not found"})
        with open(os.path.join(paths.UI_DIR, name), "rb") as f:
            self._send(200, f.read(), TYPES[ext])

    def do_POST(self):
        if not self._allowed():
            return
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if n > MAX_BODY:
                return self._send(413, {"error": "too large"})
            body = json.loads(self.rfile.read(n) or b"{}")
            if self.path == "/api/scan":
                start_scan()
                self._send(200, {"ok": True})
            elif self.path == "/api/journal":
                self._send(200, journal_action(body))
            elif self.path == "/api/settings":
                self._send(200, save_settings(body))
            elif self.path == "/api/update-apply":
                self._send(200, update("apply_installer"))
            else:
                self._send(404, {"error": "not found"})
        except (ValueError, KeyError, TypeError, AttributeError) as e:
            self._send(400, {"error": str(e)})

    def log_message(self, *args):
        pass


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = os.name != "nt"     # on Windows this would allow port sharing
    daemon_threads = True


def start_background(preferred_port=None):
    """Start scanning and serving on daemon threads; return the bound port."""
    cfg = scanner.load_config()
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


def main():
    port = start_background()
    print(f"FX Streak Scanner v{paths.version()} -> http://localhost:{port}   (Ctrl-C to stop)")
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        print("\nbye")


if __name__ == "__main__":
    main()

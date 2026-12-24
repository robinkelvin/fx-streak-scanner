#!/usr/bin/env python3
"""
Always-on web server for the FX Weekly Streak Scanner.
Pure stdlib. Serves the dashboard and auto-rescans on a schedule.

  python3 server.py        -> http://localhost:8777

Endpoints:
  /                -> dashboard
  /api/results     -> latest scan results (JSON, from cache)
  /api/scan        -> force a fresh scan now, then return results (JSON)
"""

import json
import os
import threading
import time
import http.server
import socketserver

import scanner
import paths

cfg = scanner.load_config()
PORT = cfg.get("port", 8777)
RESCAN_SECONDS = int(cfg.get("rescan_hours", 6) * 3600)

_lock = threading.Lock()
_scanning = False


def do_scan():
    global _scanning
    with _lock:
        if _scanning:
            return
        _scanning = True
    try:
        print("[scan] starting...")
        out = scanner.scan()
        print(f"[scan] done: {len(out['flagged'])} flagged, "
              f"{len(out['watchlist'])} on watchlist.")
    except Exception as e:  # noqa: BLE001
        print(f"[scan] failed: {e}")
    finally:
        with _lock:
            _scanning = False


def background_loop():
    while True:
        time.sleep(RESCAN_SECONDS)
        do_scan()


def read_results():
    path = scanner.RESULTS_PATH
    if not os.path.exists(path):
        return {"generated_at": None, "flagged": [], "watchlist": [], "errors": [],
                "min_streak": cfg.get("min_streak", 3),
                "default_filter": cfg.get("default_filter", "major"),
                "doji_body_pct": cfg.get("doji_body_pct", 0.0)}
    with open(path) as f:
        return json.load(f)


# Only requests whose Host header is loopback are served. This defeats
# DNS-rebinding, where a remote page resolves its own domain to 127.0.0.1 to
# reach this API from the browser (the rebind keeps the attacker's Host header).
ALLOWED_HOSTS = {"127.0.0.1", "localhost", "::1"}

# Endpoints with a side effect (force a scan / download + run the installer) also
# require this header. A cross-origin page cannot set a custom header without a
# CORS preflight, which this server never approves, so it cannot invoke them.
GUARD_HEADER = "X-FXS-Local"
GUARDED_PATHS = ("/api/scan", "/api/update-apply")


class Handler(http.server.BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="application/json"):
        data = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _rejected(self):
        """Return a reason string if this request must be refused, else None."""
        host = self.headers.get("Host", "")
        hostname = host.rsplit(":", 1)[0].strip("[]").lower()
        if hostname and hostname not in ALLOWED_HOSTS:
            return "forbidden host"
        # Modern browsers tag cross-site requests; block them outright.
        if self.headers.get("Sec-Fetch-Site") == "cross-site":
            return "cross-site blocked"
        if any(self.path.startswith(p) for p in GUARDED_PATHS) \
                and self.headers.get(GUARD_HEADER) != "1":
            return "local-only endpoint"
        return None

    def do_GET(self):
        reason = self._rejected()
        if reason:
            self._send(403, json.dumps({"error": reason}))
            return
        if self.path in ("/", "/index.html"):
            with open(paths.DASHBOARD_PATH, "rb") as f:
                self._send(200, f.read(), "text/html; charset=utf-8")
        elif self.path.startswith("/api/version"):
            self._send(200, json.dumps({"version": paths.version()}))
        elif self.path.startswith("/api/update-check"):
            try:
                import selfupdate
                self._send(200, json.dumps(selfupdate.check()))
            except Exception as e:  # noqa: BLE001
                self._send(200, json.dumps({"ok": False, "error": str(e)}))
        elif self.path.startswith("/api/update-apply"):
            # desktop app: download the new installer and launch it
            try:
                import selfupdate
                self._send(200, json.dumps(selfupdate.apply_installer()))
            except Exception as e:  # noqa: BLE001
                self._send(200, json.dumps({"ok": False, "error": str(e)}))
        elif self.path.startswith("/api/results"):
            self._send(200, json.dumps(read_results()))
        elif self.path.startswith("/api/scan"):
            do_scan()
            self._send(200, json.dumps(read_results()))
        else:
            self._send(404, json.dumps({"error": "not found"}))

    def log_message(self, *args):
        pass  # quiet


def start_background(host="127.0.0.1", preferred_port=None):
    """Start the scan threads and HTTP server on background daemon threads, then
    return the bound port. Used by the desktop app (desktop.py) so the dashboard
    is served locally and shown inside the app's own window."""
    if not os.path.exists(scanner.RESULTS_PATH):
        threading.Thread(target=do_scan, daemon=True).start()
    threading.Thread(target=background_loop, daemon=True).start()

    socketserver.TCPServer.allow_reuse_address = True
    httpd = None
    for p in ([preferred_port] if preferred_port else []) + [PORT, 0]:
        try:
            httpd = socketserver.ThreadingTCPServer((host, p), Handler)
            break
        except OSError:
            httpd = None
    if httpd is None:
        raise RuntimeError("could not bind a local port")
    port = httpd.server_address[1]
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return port


def main():
    # First scan on startup only if we have no cached results yet.
    if not os.path.exists(scanner.RESULTS_PATH):
        threading.Thread(target=do_scan, daemon=True).start()
    threading.Thread(target=background_loop, daemon=True).start()

    socketserver.TCPServer.allow_reuse_address = True
    # Bind loopback only — the dashboard is for this machine, never the LAN.
    with socketserver.ThreadingTCPServer(("127.0.0.1", PORT), Handler) as httpd:
        print(f"FX Streak Scanner v{paths.version()} running -> http://localhost:{PORT}")
        print(f"Auto-rescan every {cfg.get('rescan_hours', 6)}h. Ctrl-C to stop.")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nbye")


if __name__ == "__main__":
    main()

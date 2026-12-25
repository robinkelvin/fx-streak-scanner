"""Who may talk to the app, what it answers to nonsense, and what it accepts as an update."""
import ast, glob, hashlib, io, json, os, re, socket, subprocess, sys, time, unittest
from unittest import mock

from common import DATA, ROOT, call, site
import paths, scanner, selfupdate, server

MINE = {server.KEY_HEADER: server.KEY}
API = [("GET", p) for p in [*server.READ, "/api/bars?symbol=EURUSD%3DX&frame=W"]] + [("POST", p) for p in server.WRITE]


def files():
    return {p: os.path.getmtime(p) for p in glob.glob(DATA + "/**", recursive=True) if not p.endswith("app.log")}


class Door(unittest.TestCase):
    def test_every_request_needs_the_key(self):
        before = files()
        with mock.patch.object(server, "start_scan") as scan, mock.patch.object(server, "update") as update:
            for method, path in API:
                for headers in ({}, {server.KEY_HEADER: ""}, {server.KEY_HEADER: server.KEY[:-1]}, {server.KEY_HEADER: "é" * 32}, {"X-FXS-Local": "1"},
                                {"Cookie": f"key={server.KEY}"}):
                    code, _, body = call(method, path, {} if method == "POST" else None, {k: v.encode("latin-1") for k, v in headers.items()})
                    self.assertEqual((code, body), (403, b'{"error": "forbidden"}'), (method, path, headers))
            self.assertFalse(scan.called or update.called)
        self.assertEqual(files(), before)

    def test_other_websites_are_refused_even_with_the_key(self):
        for headers in ({"Host": "evil.com"}, {"Host": "127.0.0.1.evil.com:8777"}, {"Host": ""}, {"Sec-Fetch-Site": "cross-site"}, {"Sec-Fetch-Site": "same-site"}):
            for method, path in [*API, ("GET", "/"), ("GET", "/app.js")]:
                self.assertEqual(call(method, path, {} if method == "POST" else None, {**MINE, **headers})[0], 403, (path, headers))

    def test_the_key_is_long_and_different_every_time(self):
        other = subprocess.run([sys.executable, "-c", "import server; print(server.KEY)"], cwd=os.path.join(ROOT, "app"), capture_output=True, text=True).stdout.strip()
        self.assertGreaterEqual(min(len(other), len(server.KEY)), 32)
        self.assertNotEqual(other, server.KEY)

    def test_only_this_computer_can_connect(self):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 9))                                      # sends nothing, but shows our address in the network
            address = s.getsockname()[0]
        if address.startswith("127."):
            self.skipTest("no network")
        with self.assertRaises(OSError):
            socket.create_connection((address, site()), 3).close()

    def test_the_key_is_not_written_down(self):
        call("POST", "/api/log", {"text": f"error in http://127.0.0.1/?key={server.KEY}:1"})
        call("POST", "/api/log", {"text": "a\nb\0\x1b" + "x" * 5000})
        with open(paths.LOG_PATH, encoding="utf-8") as f:
            text = f.read()
        self.assertNotIn(server.KEY, text)
        self.assertRegex(text.splitlines()[-1], r"  page a b x{290,300}$")         # one line of plain text, and not too long


class Answers(unittest.TestCase):
    def test_only_the_page_itself_is_served(self):
        for name in ("/", "/app.js", "/app.css", "/drawings.js"):
            self.assertEqual(call("GET", name, headers={})[0], 200)
        for name in ("/../server.py", "/%2e%2e/server.py", "/..\\server.py", "/ui/../config.default.json", "/config.default.json", "//etc/passwd.html",
                     "/C:app.js", "/C:\\Windows\\win.ini", "/app.js::$DATA", "/app.js.", "/app.js%00.html", "/nul.js", "/con.html", "/.js", "/api", "/api/../app.js", "*"):
            self.assertEqual(call("GET", name)[0], 404, name)

    def test_the_browser_is_told_to_be_strict(self):
        for method, path, headers, want in (("GET", "/", {}, 200), ("GET", "/api/status", MINE, 200), ("GET", "/api/status", {}, 403), ("GET", "/nothing", MINE, 404), ("POST", "/api/journal", MINE, 400)):
            code, got, _ = call(method, path, None, headers)
            self.assertEqual(code, want)
            self.assertIn("default-src 'none'; script-src 'self';", got["Content-Security-Policy"])
            self.assertNotIn("unsafe-eval", got["Content-Security-Policy"])
            self.assertEqual((got["X-Content-Type-Options"], got["Referrer-Policy"], got["Cross-Origin-Resource-Policy"], got["Cache-Control"], got["Server"]),
                             ("nosniff", "no-referrer", "same-origin", "no-store", "FXS "))
            self.assertIsNone(got["Access-Control-Allow-Origin"])

    def test_nonsense_is_refused_and_changes_nothing(self):
        for path in server.WRITE:                                            # so that there is something to change
            if path in ("/api/journal", "/api/drawings", "/api/settings", "/api/log"):
                before = files()
                for body in (b"{", b"[" * 19_000, b"[1]", b'"x"', b"7", b"\xff\xfe\x00", b'{"symbol":NaN,"text":Infinity}', b'{"a":' * 3000):
                    code, _, answer = call("POST", path, body)
                    self.assertEqual(code, 400, (path, body[:20], answer))
                self.assertEqual(files(), before, path)

    def test_false_lengths_are_refused_at_once(self):
        start = time.monotonic()
        for length in ("-1", "20001", "999999999999999", "9" * 5000, "many", "1e3", "0x10", "\xb2"):
            self.assertEqual(call("POST", "/api/settings", None, {**MINE, "Content-Length": length})[0], 413, length)
        self.assertLess(time.monotonic() - start, 3)

    def test_unknown_methods_and_broken_requests(self):
        for raw in (b"DELETE /api/journal HTTP/1.1\r\n\r\n", b"GET\r\n\r\n", b"\x16\x03\x01\x02\x00\x01\x00\x01\xfc\x03\x03\r\n\r\n", b"GET / HTTP/9.9\r\n\r\n", b"GET /" + b"a" * 70_000 + b" HTTP/1.1\r\n\r\n"):
            with socket.create_connection(("127.0.0.1", site()), 5) as s:
                try:
                    s.sendall(raw)
                    self.assertNotIn(b" 200 ", s.recv(1000)[:20])
                except ConnectionError:
                    pass                                                     # hanging up is fine too
        self.assertEqual(call("GET", "/")[0], 200)


class Update(unittest.TestCase):
    """The installer is only opened if it is exactly what this project's GitHub page lists."""
    data = b"MZ pretend installer" * 9000

    def release(self, **asset):
        name = "KKBlue-Setup-99.0.0.exe"
        good = {"name": name, "size": len(self.data), "digest": "sha256:" + hashlib.sha256(self.data).hexdigest(),
                "browser_download_url": f"https://github.com/robinkelvin/fx-streak-scanner/releases/download/v99.0.0/{name}"}
        return {"tag_name": "v99.0.0", "assets": [{"name": "other.exe"}, {**good, **asset}]}

    def download(self, release, sent=None):
        with mock.patch.object(selfupdate, "_open", lambda url, timeout: io.BytesIO(sent or self.data)):
            return selfupdate.download("robinkelvin/fx-streak-scanner", release)

    def test_the_right_file_is_kept(self):
        renamed = "https://github.com/robinkelvin/new-name/releases/download/v99.0.0/KKBlue-Setup-99.0.0.exe"       # GitHub forwards from the old one
        for release in (self.release(), self.release(browser_download_url=renamed)):
            path = self.download(release)
            with open(path, "rb") as f:
                self.assertEqual(f.read(), self.data)
            os.remove(path), os.rmdir(os.path.dirname(path))

    def test_anything_else_is_thrown_away(self):
        made, real = [], selfupdate.tempfile.mkdtemp
        with mock.patch.object(selfupdate.tempfile, "mkdtemp", lambda **k: made.append(real(**k)) or made[-1]):
            for sent in (self.data[:-1] + b"!", self.data[:-1], self.data + b"!", b"<html>"):
                with self.assertRaisesRegex(ValueError, "damaged"):
                    self.download(self.release(), sent)
            for wrong in (dict(digest=None), dict(digest="md5:" + "0" * 32), dict(digest="sha256:0"), dict(size=0), dict(size=10**10), dict(name="Setup.exe"),
                          dict(browser_download_url="https://github.com/someone/else/releases/download/v99.0.0/x.exe"),
                          dict(browser_download_url="https://github.com/robinkelvin-2/fx-streak-scanner/releases/download/v99.0.0/x.exe"),
                          dict(browser_download_url="https://github.com.robinkelvin.example/robinkelvin/x.exe"), dict(browser_download_url="http://github.com/robinkelvin/fx-streak-scanner/releases/download/x.exe")):
                with self.assertRaises(ValueError, msg=wrong):
                    self.download(self.release(**wrong))
        self.assertEqual([p for p in made if os.path.exists(p)], [])

    def test_newer_means_newer(self):
        for tag, want in (("v99.0.0", True), ("v" + paths.version(), False), ("v2.0.3", False), ("v3.0.10", True)):
            with mock.patch.object(selfupdate, "_open", lambda url, timeout: io.BytesIO(json.dumps({"tag_name": tag, "assets": []}).encode())):
                self.assertEqual(selfupdate.check()["update_available"], want, tag)

    def test_switched_off_means_no_request(self):
        with mock.patch.object(scanner, "load_config", lambda: {"auto_update": False, "update_repo": "a/b"}), mock.patch.object(selfupdate, "_open", side_effect=AssertionError):
            self.assertFalse(selfupdate.check()["update_available"])
            with self.assertRaisesRegex(ValueError, "up to date"):
                selfupdate.install()


class Source(unittest.TestCase):
    """Rules for the code itself."""

    def read(self, pattern):
        for path in glob.glob(os.path.join(ROOT, *pattern.split("/"))):
            with open(path, encoding="utf-8") as f:
                yield os.path.basename(path), f.read()

    def test_nothing_but_python_itself_is_used(self):
        own = {name[:-3] for name, _ in self.read("app/*.py")}
        for name, text in self.read("app/*.py"):
            for node in ast.walk(ast.parse(text)):
                used = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module] if isinstance(node, ast.ImportFrom) else []
                for module in used:
                    self.assertIn(module.split(".")[0], sys.stdlib_module_names | own | {"webview", "certifi", "AppKit"}, name)
                if isinstance(node, ast.Call):
                    self.assertNotIn(ast.unparse(node.func), ("eval", "exec", "os.system", "os.popen", "pickle.loads", "__import__"), name)

    def test_the_page_loads_nothing_from_elsewhere(self):
        for name, text in [*self.read("app/ui/index.html"), *self.read("app/ui/app.css")]:
            self.assertNotRegex(text, r"https?:|@import|<script>|\son\w+=", name)
        for name, text in self.read("app/ui/*.js"):
            if name != "lightweight-charts.js":
                self.assertNotRegex(text, r"\beval\(|new Function|document\.write", name)
                self.assertEqual(set(re.findall(r"https?://([^/`\"' ]+)", text)) - {"www.tradingview.com", "www.w3.org"}, set(), name)      # a link to click, and the name of the SVG format

    def test_everything_the_build_uses_is_pinned(self):
        for name, text in self.read("packaging/requirements-*.txt"):
            for block in re.split(r"\n(?=\w)", text.split("\n", 1)[1]):
                self.assertRegex(block.strip(), r"^[\w.-]+==[\w.]+( \\\n    --hash=sha256:[0-9a-f]{64})+$", name)
        for name, text in self.read(".github/workflows/*.yml"):
            for action in re.findall(r"uses: (\S+)", text):
                self.assertRegex(action, r"^\./|@[0-9a-f]{40}$", name)


if __name__ == "__main__":
    unittest.main()

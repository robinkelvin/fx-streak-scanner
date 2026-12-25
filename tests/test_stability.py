"""Bad days: no internet, a Yahoo that misbehaves, damaged files, a full disk, wrong clocks, closing at a bad moment."""
import datetime as dt, glob, json, os, shutil, socket, subprocess, sys, threading, time, unittest
from concurrent.futures import ThreadPoolExecutor
from unittest import mock

from common import DATA, ROOT, Yahoo, call, site
import drawings, journal, market, paths, scanner, server

UTC = dt.timezone.utc
FEW = {"pairs": [{"symbol": s + "=X"} for s in ("EURUSD", "GBPJPY", "AUDCAD", "EURCHF", "NZDCAD", "USDCNY", "USDTRY", "EURNOK")]}


def empty():
    """Start again with an empty data folder."""
    for path in glob.glob(DATA + "/*"):
        shutil.rmtree(path) if os.path.isdir(path) else os.remove(path)
    scanner._config.cache_clear()


def fast():
    """No waiting between attempts, but .sleep remembers if there would have been any."""
    return mock.patch.object(market, "time", mock.Mock(time=time.time, monotonic=time.monotonic))


class Scan(unittest.TestCase):
    def setUp(self):
        empty()
        paths.write_json(paths.CONFIG_PATH, FEW)
        self.yahoo = Yahoo()

    def tearDown(self):
        self.yahoo.stop()

    def saved(self):
        with open(paths.SNAPSHOT_PATH, "rb") as f:
            return f.read()

    def test_a_small_update_gives_the_same_result_as_a_full_download(self):
        first = scanner.scan()
        self.assertEqual((len(first["pairs"]), first["errors"]), (8, []))
        full, self.yahoo.asked[:] = len(self.yahoo.asked), []
        second = scanner.scan()
        self.assertEqual(len(self.yahoo.asked), full)
        self.assertNotIn("all", [span for *_, span in self.yahoo.asked])            # only the last few weeks
        for a, b in zip(first["pairs"], second["pairs"]):
            self.assertEqual({**a, "noisy": 0}, {**b, "noisy": 0})
        self.assertEqual(first["evidence"]["rows"], second["evidence"]["rows"])

    def test_connections_are_kept_open(self):
        scanner.scan()
        self.assertLessEqual(self.yahoo.connections, scanner.WORKERS)
        self.yahoo.mode, self.yahoo.connections = "hangup", 0                       # says it stays, and goes: that must not hurt
        with fast() as clock:
            self.assertEqual(scanner.scan()["errors"], [])
        clock.sleep.assert_not_called()
        self.assertGreater(self.yahoo.connections, scanner.WORKERS)

    def test_when_yahoo_fails_the_old_scan_stays(self):
        for before in (False, True):                                                # first with nothing saved, then with a good scan
            old, cached = self.saved() if before else None, glob.glob(paths.CACHE_DIR + "/*")
            for path in cached:                                                     # time for the monthly download of everything
                paths.write_json(path, {**paths.read_json(path, {}), "full_at": 0})
            weeks = len(market.cached_weekly("USDTRY=X"))
            for mode in ("broken", "garbage", "empty", "none", "cut", "short", "holes"):
                self.yahoo.mode = mode
                with fast(), self.assertRaises(RuntimeError, msg=mode):
                    scanner.scan()
                self.assertEqual(self.saved() if before else os.path.exists(paths.SNAPSHOT_PATH), old if before else False, mode)
                self.assertEqual((len(glob.glob(paths.CACHE_DIR + "/*")), len(market.cached_weekly("USDTRY=X"))), (len(cached), weeks), mode)
            self.yahoo.mode = "ok"
            self.assertEqual(scanner.scan()["errors"], [])                          # and nothing bad was remembered

    def test_one_bad_pair_does_not_stop_the_others(self):
        self.yahoo.unknown = {"USDTRY=X"}
        with fast():
            out = scanner.scan()
        self.assertEqual((len(out["pairs"]), [e["name"] for e in out["errors"]]), (7, ["USD/TRY"]))
        self.yahoo.unknown = {"EURUSD=X"}                                           # had worked before: older prices, marked as late
        with fast():
            out = scanner.scan()
        self.assertEqual([p["name"] for p in out["pairs"] if p["late"]], ["EUR/USD"])

    def test_an_answer_that_never_comes_is_asked_for_again(self):
        self.yahoo.stuck, start = {"GBPJPY=X", "USDTRY=X"}, time.monotonic()
        with fast(), mock.patch.object(market, "PATIENCE", .5):
            out = scanner.scan()
        self.assertEqual((len(out["pairs"]), out["errors"], self.yahoo.stuck), (8, [], set()))
        self.assertLess(time.monotonic() - start, 3.5)

    def test_too_many_requests_means_silence(self):
        self.yahoo.mode = "limited"
        with self.assertRaisesRegex(RuntimeError, "^limited$"):
            scanner.scan()
        self.assertLessEqual(len(self.yahoo.asked), scanner.WORKERS + 1)
        self.yahoo.asked.clear()
        with self.assertRaisesRegex(RuntimeError, "^limited$"):
            scanner.scan()
        self.assertEqual(self.yahoo.asked, [])
        market._quiet_until = 0

    def test_no_internet_is_noticed_quickly(self):
        start = time.monotonic()
        for error in (socket.gaierror(8, "not known"), ConnectionRefusedError(61, "refused")):
            with mock.patch.object(market, "_connect", side_effect=error), self.assertRaisesRegex(RuntimeError, "^offline$"):
                scanner.scan()
        self.assertLess(time.monotonic() - start, 2)

    def test_a_wrong_clock_does_not_freeze_the_prices(self):
        paths.write_json(paths.CONFIG_PATH, {"pairs": FEW["pairs"][:2]})
        scanner._config.cache_clear()
        now = dt.datetime.now(UTC)
        self.yahoo.now += 400 * 86400
        with mock.patch.object(scanner.dt, "datetime", mock.Mock(wraps=dt.datetime, now=lambda tz: now + dt.timedelta(days=400))):
            snap = scanner.scan()                                                   # the computer thinks it is next year
        self.assertTrue(scanner.is_due(snap, now))
        self.yahoo.now -= 400 * 86400
        out = scanner.scan()
        self.assertFalse(scanner.is_due(out, now) and scanner.is_due(out, dt.datetime.now(UTC)))
        self.assertEqual([p["name"] for p in out["pairs"] if p["late"]], [])


class Files(unittest.TestCase):
    def setUp(self):
        empty()

    def test_damaged_files_never_stop_the_app(self):
        yahoo = Yahoo()
        paths.write_json(paths.CONFIG_PATH, FEW)
        scanner.scan()
        journal.add(dict(symbol="EURUSD=X", name="EUR/USD", side=1, entry=1.1, stop=1.09, target=1.12))
        drawings.save("EURUSD=X", [{"kind": "level", "at": [[0, 1.1]]}])
        server.settings({"lang": "zh"})
        for path in (paths.CONFIG_PATH, paths.SETTINGS_PATH, paths.JOURNAL_PATH, paths.DRAWINGS_PATH, paths.SNAPSHOT_PATH,
                     market._path(paths.CACHE_DIR, "EURUSD=X"), market._path(paths.INTRADAY_DIR, "EURUSD=X")):
            with open(path, "rb") as f:
                was = f.read()
            for junk in (b"", was[:len(was) // 2], b"\x00\xff" * 500, b"null", b"[]" if was[:1] == b"{" else b"{}", b"7", b"[" * 100_000):
                with open(path, "wb") as f:
                    f.write(junk)
                os.utime(path, (1, len(junk)))                                      # the config is read again when its date changes
                for ask in (*server.READ, "/api/bars?symbol=EURUSD%3DX&frame=W", "/api/bars?symbol=EURUSD%3DX&frame=4H"):
                    if ask != "/api/update-check":
                        code, _, body = call("GET", ask)
                        self.assertEqual(code, 200, (os.path.basename(path), junk[:9], ask, body[:200]))
                if path in (paths.SETTINGS_PATH, paths.JOURNAL_PATH, paths.DRAWINGS_PATH):      # made by the user: set aside, not lost
                    with open(path + ".broken", "rb") as f:
                        self.assertEqual(f.read(), junk)
            if path != paths.CONFIG_PATH:                                           # (that would now be all 113 pairs)
                self.assertEqual(scanner.scan()["errors"], [])
            with open(path, "wb") as f:
                f.write(was)
        yahoo.stop()

    def test_typing_mistakes_in_the_config_are_ignored(self):
        shipped = paths.read_json(paths.DEFAULT_CONFIG_PATH, {})
        for own, want in (({"port": "8777"}, {"port": shipped["port"]}), ({"port": 80}, {"port": shipped["port"]}), ({"rescan_hours": 0}, {"rescan_hours": shipped["rescan_hours"]}),
                          ({"doji_body_pct": None}, {"doji_body_pct": shipped["doji_body_pct"]}), ({"auto_update": "no"}, {"auto_update": True}), ({"auto_update": False}, {"auto_update": False}),
                          ({"update_repo": "https://evil.com/x"}, {"update_repo": shipped["update_repo"]}), ({"pairs": []}, {"pairs": shipped["pairs"]}), ({"pairs": "EURUSD"}, {"pairs": shipped["pairs"]}),
                          ({"pairs": [{"symbol": "EURUSD=X", "name": "<img src=x>"}, {"symbol": "../../x"}, 5, {"symbol": "EURUSD=X"}]}, {"pairs": [{"symbol": "EURUSD=X", "name": "EUR/USD"}]})):
            with open(paths.CONFIG_PATH, "wb") as f:
                f.write(b"\xef\xbb\xbf" + json.dumps(own).encode())                 # Notepad puts these three bytes first
            scanner._config.cache_clear()
            cfg = scanner.load_config()
            self.assertEqual({k: cfg[k] for k in want}, want, own)

    def test_reading_and_writing_at_the_same_time(self):
        path, stop, seen = os.path.join(DATA, "busy.json"), time.monotonic() + 2, []
        paths.write_json(path, [0] * 5000)

        def write(n):
            while time.monotonic() < stop:
                paths.write_json(path, [n] * 5000)

        def read(_):
            while time.monotonic() < stop:
                v = paths.read_json(path, [])
                seen.append(len(v) == 5000 and len(set(v)) == 1)
        with ThreadPoolExecutor(8) as pool:
            for job in [pool.submit(f, i) for i in range(4) for f in (write, read)]:
                job.result()
        self.assertTrue(all(seen) and len(seen) > 50, len(seen))
        self.assertEqual(glob.glob(DATA + "/*.tmp"), [])

    def test_two_changes_at_once_are_both_kept(self):
        plan = dict(symbol="EURUSD=X", name="EUR/USD", side=1, entry=1.1, stop=1.09, target=1.12)
        with ThreadPoolExecutor(8) as pool:
            list(pool.map(lambda i: journal.add(plan), range(24)))
            list(pool.map(lambda s: drawings.save(s["symbol"], [{"kind": "level", "at": [[0, 1]]}]), FEW["pairs"]))
        self.assertEqual((len(journal.load()), len(drawings.load())), (24, 8))

    def test_a_full_disk_loses_nothing(self):
        journal.add(dict(symbol="EURUSD=X", name="EUR/USD", side=1, entry=1.1, stop=1.09, target=1.12))
        with mock.patch.object(paths.os, "fsync", side_effect=OSError(28, "No space left on device")):
            code = call("POST", "/api/journal", dict(action="add", symbol="EURUSD=X", name="x", side=1, entry=1.1, stop=1.09, target=1.12))[0]
        self.assertEqual((code, len(journal.load()), glob.glob(DATA + "/*.tmp")), (500, 1, []))

    def test_leftovers_are_cleared_and_the_log_stays_small(self):
        for name, age in (("journal.json.1.2.tmp", 7200), ("journal.json.3.4.tmp", 5)):
            with open(os.path.join(DATA, name), "w") as f:
                f.write("half")
            os.utime(os.path.join(DATA, name), (time.time() - age,) * 2)
        paths.tidy()
        self.assertEqual([os.path.basename(p) for p in glob.glob(DATA + "/*.tmp")], ["journal.json.3.4.tmp"])
        with mock.patch("builtins.print"):
            for _ in range(3000):
                paths.log("收盘 " * 40)
        self.assertLess(os.path.getsize(paths.LOG_PATH), 210_000)


class Life(unittest.TestCase):
    def setUp(self):
        empty()
        paths.ensure_config()

    def test_a_busy_page_gets_every_answer(self):
        self.assertEqual(call("GET", "/")[0], 200)
        before = threading.active_count()
        silent = [socket.create_connection(("127.0.0.1", site()), 5) for _ in range(60)]        # connect and never ask anything
        with ThreadPoolExecutor(40) as pool:
            start = time.monotonic()
            self.assertEqual({r[0] for r in pool.map(lambda i: call("GET", ("/", "/api/status", "/api/settings", "/lightweight-charts.js")[i % 4]), range(600))}, {200})
            self.assertLess(time.monotonic() - start, 20)
        for s in silent:
            s.close()
        end = time.monotonic() + 10
        while threading.active_count() > before + 1 and time.monotonic() < end:
            time.sleep(.1)
        self.assertLessEqual(threading.active_count(), before + 1)

    def test_the_port_may_be_taken(self):
        with mock.patch.object(server, "scan_loop"):
            ports = [server.start_background(), server.start_background()]
        self.assertEqual(len(set(ports)), 2)
        for port in ports:
            socket.create_connection(("127.0.0.1", port), 3).close()

    def test_scanning_goes_on_after_any_error(self):
        turns = []

        def sleep(seconds):
            turns.append(seconds)
            if len(turns) == 4:
                raise SystemExit
        with mock.patch.object(server, "time", mock.Mock(sleep=sleep, monotonic=time.monotonic)), \
                mock.patch.object(scanner, "is_due", side_effect=[ValueError, OSError, RecursionError, KeyError]), self.assertRaises(SystemExit):
            server.scan_loop(6)
        self.assertEqual(turns, [60] * 4)

    def test_closing_at_a_bad_moment(self):
        """In the middle of a scan that hangs, while journal, drawings and settings are being saved: out at once, and nothing half written."""
        code = """
import os, sys, threading, time
sys.path.insert(0, "app")
import drawings, journal, market, server
market._connect = lambda: time.sleep(60)
server.start_background()
def busy(work):
    while True: work()
for work in (lambda: journal.add(dict(symbol="EURUSD=X", name="EUR/USD", side=1, entry=1.1, stop=1.09, target=1.12)),
             lambda: drawings.save("EURUSD=X", [{"kind": "level", "at": [[0, 1.1]]}] * 200), lambda: server.settings({"risk": 2})):
    threading.Thread(target=busy, args=(work,), daemon=True).start()
time.sleep(.6)
assert server.state["scanning"]
print(time.time(), flush=True)
server.leave()
"""
        for _ in range(3):
            run = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, timeout=30)
            took = time.time() - float(run.stdout.split()[-1])
            self.assertEqual((run.returncode, run.stderr), (0, ""))
            self.assertLess(took, 2)
            self.assertEqual(glob.glob(DATA + "/*.tmp"), [])
            for path in (paths.JOURNAL_PATH, paths.DRAWINGS_PATH, paths.SETTINGS_PATH):
                with open(path, encoding="utf-8") as f:
                    self.assertTrue(json.load(f))


if __name__ == "__main__":
    unittest.main()

"""How fast the app works and how much memory it needs. The limits are wide, because the test machines are
slow and differ; the numbers that were measured are printed."""
import os, socket, subprocess, sys, time, unittest

from common import DATA, ROOT, Yahoo, call, memory
import paths, scanner, server


def clock(f, *args):
    start = time.perf_counter()
    out = f(*args)
    return out, time.perf_counter() - start


class Speed(unittest.TestCase):
    def test_all_pairs(self):
        """Every pair, from the first download to what the chart asks for. Yahoo answers at once here, so this is the app's own share."""
        paths.ensure_config()
        scanner._config.cache_clear()
        yahoo = Yahoo()
        for p in scanner.load_config()["pairs"]:                      # Yahoo's own work is not what we measure
            for interval, span in (("1wk", None), ("1d", None), ("60m", "730d"), ("1wk", "3mo"), ("1d", "3mo"), ("60m", "5d")):
                yahoo.reply(p["symbol"], interval, span)
        before = memory(os.getpid())
        out, first = clock(scanner.scan)
        _, again = clock(scanner.scan)
        yahoo.stop()
        self.assertEqual((len(out["pairs"]), out["errors"]), (113, []))
        report = [f"scan {first:.1f} s, next one {again:.1f} s, memory {before} -> {memory(os.getpid())} MB"]
        self.assertLess(first, 40)
        self.assertLess(again, 20)

        for frame in ("W", "D", "4H"):
            took = sorted(clock(call, "GET", f"/api/bars?symbol=EURUSD%3DX&frame={frame}")[1] for _ in range(15))[7]
            report.append(f"{frame} candles {took * 1000:.0f} ms")
            self.assertLess(took, .5)
        took = sorted(clock(call, "GET", "/api/status")[1] for _ in range(30))[15]
        report.append(f"status {took * 1000:.1f} ms")
        self.assertLess(took, .1)

        now = memory(os.getpid())                                     # nothing may pile up
        for _ in range(400):
            call("GET", "/api/bars?symbol=EURUSD%3DX&frame=W")
        grown = memory(os.getpid()) - now
        report.append(f"after 400 more charts {grown:+d} MB")
        self.assertLess(grown, 40)
        size = sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(DATA) for f in fs) / 1e6
        print("\nspeed: " + ", ".join(report) + f", {size:.1f} MB on disk")

    def test_start(self):
        """From starting Python to the first answer"""
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        code = f"import sys; sys.path.insert(0, 'app'); import threading, server; server.scan_loop = lambda h: None; server.start_background({port}); threading.Event().wait()"
        start = time.perf_counter()
        app = subprocess.Popen([sys.executable, "-c", code], cwd=ROOT)
        try:
            while True:
                try:
                    socket.create_connection(("127.0.0.1", port), 1).close()
                    break
                except OSError:
                    self.assertLess(time.perf_counter() - start, 20)
                    time.sleep(.01)
            print(f"\nspeed: the server answers {time.perf_counter() - start:.2f} s after the start, with {memory(app.pid)} MB")
        finally:
            app.kill(), app.wait()


if __name__ == "__main__":
    unittest.main()

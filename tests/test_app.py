"""The rules: dates, prices, ratings, the trade journal and what the window asks the server.

    python3 -m unittest discover tests          (no internet, nothing to install)"""
import datetime as dt, json, random, unittest

from common import call
import chart, drawings, engine, journal, market, paths, scanner

UTC = dt.timezone.utc


def ts(*a):
    return int(dt.datetime(*a, tzinfo=UTC).timestamp())


def reply(rows):
    return {"timestamp": [r[0] for r in rows], "indicators": {"quote": [
        {k: [r[i + 1] for r in rows] for i, k in enumerate(("open", "high", "low", "close"))}]}}


def walk(n=200, seed=1):
    rnd, price, out = random.Random(seed), 1.1, []
    day = dt.date(2020, 1, 6)
    for i in range(n):
        o, c = price, price * (1 + rnd.gauss(0, .01))
        out.append({"week": (day + dt.timedelta(weeks=i)).isoformat(), "o": o, "c": c,
                    "h": max(o, c) * 1.004, "l": min(o, c) * .996})
        price = c
    return out


class Calendar(unittest.TestCase):
    def test_week_closes_friday_evening_not_monday(self):
        before = dt.datetime(2026, 12, 25, 21, 59, tzinfo=UTC)
        self.assertEqual(market.last_closed_week(before).isoformat(), "2026-12-14")
        self.assertEqual(market.last_closed_week(before + dt.timedelta(minutes=1)).isoformat(), "2026-12-21")

    def test_scan_is_due_after_a_new_close(self):
        snap = {"schema": scanner.SCHEMA, "generated": ts(2026, 12, 25, 21)}
        self.assertTrue(scanner.is_due(snap, dt.datetime(2026, 12, 26, 9, tzinfo=UTC)))
        snap["generated"] = ts(2026, 12, 25, 23)
        self.assertFalse(scanner.is_due(snap, dt.datetime(2026, 12, 26, 9, tzinfo=UTC)))
        self.assertTrue(scanner.is_due(None, dt.datetime(2026, 12, 26, 9, tzinfo=UTC)))

    def test_days_turn_at_the_new_york_close_all_year(self):
        for month, day, hour in ((12, 21, 22), (7, 6, 21), (3, 9, 21), (11, 2, 22)):      # the last two: just after the clocks change
            close = ts(2026, month, day, hour)
            self.assertEqual(market.day_key(close - 1), f"2026-{month:02}-{day:02}")
            self.assertEqual(market.day_key(close), f"2026-{month:02}-{day + 1:02}")
            self.assertEqual(market._slot(close + 5), close)

    def test_market_hours(self):
        for args, want in (((2026, 12, 25, 21, 59), True), ((2026, 12, 25, 22), False), ((2026, 12, 27, 21, 59), False), ((2026, 12, 27, 22), True)):
            self.assertEqual(market.is_open(dt.datetime(*args, tzinfo=UTC)), want, args)


class Data(unittest.TestCase):
    def test_split_forming_week_is_merged_and_dst_stamps_align(self):
        bars = market.to_weekly(reply([
            (ts(2026, 6, 7, 23), 1.0, 1.2, .9, 1.1),            # Sunday 23:00 = Monday in London
            (ts(2026, 12, 21), 1.1, 1.15, 1.05, 1.12), (ts(2026, 12, 25, 6), 1.12, 1.3, 1.1, 1.2)]))
        self.assertEqual([b["week"] for b in bars], ["2026-06-08", "2026-12-21"])
        self.assertEqual(bars[1], {"week": "2026-12-21", "o": 1.1, "h": 1.3, "l": 1.05, "c": 1.2})

    def test_saturday_weeks_are_refused(self):
        with self.assertRaises(ValueError):
            market.to_weekly(reply([(ts(2026, 12, 5) + i * 604800, 1, 1, 1, 1) for i in range(3)]))

    def test_history_request_starts_on_a_monday(self):
        start = int(market.FULL_HISTORY.split("period1=")[1].split("&")[0])
        self.assertEqual(dt.datetime.fromtimestamp(start, UTC).weekday(), 0)

    def test_bad_ticks_are_removed(self):
        bars = walk(20)
        bars[10] = dict(bars[10], c=bars[10]["c"] * 100)
        bars[12] = dict(bars[12], h=bars[12]["l"])
        out, fixed = market.clean(bars)
        self.assertEqual(len(out), 19)
        self.assertEqual(len(fixed), 2)
        self.assertTrue(all(b["l"] <= min(b["o"], b["c"]) and b["h"] >= max(b["o"], b["c"]) for b in out))


    def test_hourly_faults_are_undone(self):
        rows, start = [], ts(2026, 12, 14)
        for i in range(96):
            o, c = (1.0, 1.001) if i % 2 else (1.001, 1.0)
            rows.append([start + i * 3600, o, 1.002, .999 - .0007, c])         # every low 7 pips too low
        roll = next(r for r in rows if market.broker(r[0]).hour == 0)
        roll[2], roll[3] = 1.03, .97                                           # false wicks at the rollover
        out, skew = market.to_hours(reply(rows))
        self.assertAlmostEqual(skew, .0007)
        self.assertTrue(all(abs(r[3] - .999) < 1e-9 and abs(r[2] - 1.002) < 1e-9 for r in out))

    def test_one_bad_source_cannot_spoil_a_week(self):
        bar = lambda week, o, h, l, c: {"week": week, "o": o, "h": h, "l": l, "c": c}
        weeks = [bar("2026-12-07", 1.0, 1.02, .90, .95), bar("2026-12-14", 1.01, 1.02, 1.0, 1.01)]     # low and close are wrong
        days = {"2026-12-07": [(i, 1.0, 1.02, .99) for i in range(5)]}
        fixed = market.repair(weeks, days, {"2026-12-07": [1.021, .989, 0, 9, 1.011]})[0]
        self.assertEqual((fixed["h"], fixed["l"], fixed["c"]), (1.02, .989, 1.01))
        fixed = market.repair(weeks, days, {"2026-12-07": [1.021, .985, 1.021, .985, 1.011]})[0]      # a low set in the last hours counts
        self.assertEqual((fixed["h"], fixed["l"]), (1.021, .985))
        old = market.repair([dict(weeks[0], c=1.0), weeks[1]], days, {})[0]                           # Friday's open posing as the close
        self.assertEqual((old["l"], old["c"]), (.99, 1.01))


class Chart(unittest.TestCase):
    now = dt.datetime(2026, 12, 23, 12, tzinfo=UTC)

    @classmethod
    def setUpClass(cls):
        monday, bars = dt.date(2026, 12, 14), walk(150)
        cls.weeks = [dict(b, week=(monday - dt.timedelta(weeks=149 - i)).isoformat()) for i, b in enumerate(bars)]
        last = cls.weeks[-1]
        cls.four = [[ts(2026, 12, 13, 22) + i * 14400, last["o"], last["h"] * 1.1, last["l"], last["c"]] for i in range(30)] \
            + [[ts(2026, 12, 20, 22) + i * 14400, 1.0, 1.0 + i / 1000, .99, 1.0] for i in range(16)]
        paths.write_json(market._path(paths.CACHE_DIR, "EURGBP=X"), {"v": market.CACHE, "full_at": 0, "bars": cls.weeks})
        paths.write_json(market._path(paths.INTRADAY_DIR, "EURGBP=X"), {"v": market.CACHE, "at": 0, "full_at": 0, "skew": 0, "bars": cls.four})

    def get(self, frame):
        return chart.candles("EURGBP=X", frame, now=self.now)

    def test_this_week_is_added_from_4_hour_candles(self):
        r = self.get("W")
        self.assertEqual(r["bars"][-1][:5], ["2026-12-21", 1.0, 1.015, .99, 1.0])
        self.assertEqual((len(r["bars"]), r["price"]), (151, 1.0))

    def test_no_candle_leaves_its_week(self):
        top = self.weeks[-1]["h"]
        self.assertAlmostEqual(max(b[2] for b in self.get("4H")["bars"][:30]), top, 5)
        self.assertAlmostEqual(self.get("D")["bars"][0][2], top, 5)

    def test_average_is_the_one_known_at_the_time(self):
        feats = engine.features(self.weeks)
        for frame in ("D", "4H"):
            bars = self.get(frame)["bars"]
            self.assertAlmostEqual(bars[0][5], feats[-2]["ema"], 5)
            self.assertAlmostEqual(bars[-1][5], feats[-1]["ema"], 5)

    def test_levels_sit_on_the_right_side_of_the_price(self):
        for price in (.9, 1.0, 1.05, 1.1, 1.3):
            low, high = engine.swing_levels(self.weeks, price)
            self.assertTrue((low is None or low < price) and (high is None or high > price))


class Engine(unittest.TestCase):
    def test_features_never_see_the_future(self):
        bars = walk()
        full = engine.features(bars)
        for t in (80, 130, 199):
            self.assertEqual(engine.features(bars[:t + 1])[-1], full[t])

    def test_run_counts_and_doji_breaks(self):
        b = lambda o, c: {"o": o, "c": c, "h": max(o, c) + .1, "l": min(o, c) - .1}
        f = engine.features([b(1, 2), b(2, 3), b(3, 3.01), b(3, 2), b(2, 1)])
        self.assertEqual([(x["dir"], x["run"]) for x in f], [(1, 1), (1, 2), (0, 0), (-1, 1), (-1, 2)])

    def test_rating_rules(self):
        for args, want in ((("cross", 2.5, 1), "high"), (("cross", 2.0, 3), "high"), (("cross", 2.0, 2), "medium"),
                           (("cross", 1.9, 9), "low"), (("major", 3.7, 6), "low"), (("cross", 1.4, 9), None),
                           (("exotic", 9, 9), None)):
            self.assertEqual(engine.rating(*args), want, args)

    def test_a_streak_only_helps_in_the_direction_of_the_move(self):
        p = {"group": "cross", "stretch": -2.1, "side": 1, "run": 3, "dir": -1}
        self.assertEqual(scanner.classify(p), "high")
        self.assertEqual(scanner.classify(dict(p, dir=1)), "medium")          # already rising for 3 weeks
        self.assertEqual(scanner.classify(dict(p, stretch=-.4)), "streak")

    def test_random_prices_show_no_edge(self):
        evs = [e for s in range(12) for b in [walk(900, s)] for e in engine.events("cross", b, engine.features(b))]
        self.assertNotEqual(engine.summarise([e for e in evs if e.size >= 2])["n"], 0)
        self.assertEqual(engine.verdict(engine.summarise([e for e in evs if e.size >= 2])), "none")

    def test_same_bet_twice_is_one_bet(self):
        r = {f"w{i}": random.Random(i).gauss(0, 1) for i in range(60)}
        flip = {k: -v for k, v in r.items()}
        th = engine.concentration([{"symbol": "EURUSD=X", "side": 1}, {"symbol": "USDCHF=X", "side": -1}],
                                  {"EURUSD=X": r, "USDCHF=X": flip})
        self.assertEqual((th["ccy"], th["side"], th["count"], th["bets"]), ("USD", "sell", 2, 1.0))


class Journal(unittest.TestCase):
    row = dict(side=1, entry=1.10, stop=1.09, target=1.13, opened="2026-01-05", status="open")

    def test_settlement(self):
        for days, want in (
            ([("2026-01-05", 1.2, 1.0), ("2026-01-06", 1.14, 1.10)], ("target", 3.0)),   # entry day ignored
            ([("2026-01-06", 1.14, 1.08)], ("stopped", -1.0)),                            # both hit: assume stop
            ([("2026-01-06", 1.12, 1.095)], ("open", None))):
            r = dict(self.row, r=None)
            journal.settle(r, days)
            self.assertEqual((r["status"], r["r"]), want)

    def test_impossible_plan_is_refused(self):
        with self.assertRaises(ValueError):
            journal.add(dict(symbol="EURUSD=X", name="EUR/USD", side=1, entry=1.1, stop=1.2, target=1.3))


class Api(unittest.TestCase):
    def ask(self, *args):
        code, _, body = call(*args)
        self.assertEqual(code, 200, body)
        return json.loads(body)

    def test_bars_only_for_known_pairs_and_frames(self):
        for q, want in (("symbol=EURUSD%3DX&frame=W", 200), ("symbol=EURUSD%3DX&frame=1m", 404), ("symbol=EURUSD%3DX", 404),
                        ("symbol=..%2F..%2Fsettings&frame=W", 404), ("symbol=AAPL&frame=W&live=1", 404), ("", 404)):
            self.assertEqual(call("GET", "/api/bars?" + q)[0], want, q)

    def test_journal_round_trip(self):
        plan = dict(action="add", symbol="EURUSD=X", name="EUR/USD", side=1, entry=1.1, stop=1.09, target=1.12, lots=.1)
        row = self.ask("POST", "/api/journal", plan)[0]
        self.assertEqual(self.ask("POST", "/api/journal", {"action": "close", "id": row["id"], "price": 1.115})[0]["r"], 1.5)
        self.assertEqual(self.ask("POST", "/api/journal", {"action": "delete", "id": row["id"]}), [])
        for wrong in (dict(stop=2), dict(entry="nan"), dict(target="inf"), dict(side=0), dict(stop=-1), dict(entry=None)):
            self.assertEqual(call("POST", "/api/journal", {**plan, **wrong})[0], 400, wrong)
        self.assertEqual(call("POST", "/api/journal", dict(plan, symbol="AAPL"))[0], 404)
        self.assertEqual(self.ask("GET", "/api/journal"), [])

    def test_settings_take_over_only_what_makes_sense(self):
        s = self.ask("POST", "/api/settings", {"lang": "zh", "risk": .5, "balance": -5, "currency": "<b>", "magnet": 0, "other": 1})
        self.assertEqual(s, {"lang": "zh", "risk": .5, "balance": 10000, "currency": "USD", "magnet": True})
        self.assertEqual(self.ask("GET", "/api/settings"), s)

    def test_drawings_are_kept_per_pair(self):
        fib = {"kind": "fib", "at": [[1700000000, 1.2], [1710000000, 1.1]]}
        for symbol in ("EURUSD=X", "GBPJPY=X"):
            self.ask("POST", "/api/drawings", {"symbol": symbol, "items": [fib, {"kind": "level", "at": [[1700000000, 1.15]]}]})
        self.ask("POST", "/api/drawings", {"symbol": "GBPJPY=X", "items": []})
        self.assertEqual({k: [d["kind"] for d in v] for k, v in self.ask("GET", "/api/drawings").items()}, {"EURUSD=X": ["fib", "level"]})
        for items in ([{"kind": "circle", "at": fib["at"]}], [{"kind": "fib", "at": fib["at"][:1]}], [{"kind": "level", "at": [[0, -1]]}],
                      [{"kind": "level", "at": [["now", 1]]}], [fib] * (drawings.MOST + 1), "fib", None, 5):
            self.assertEqual(call("POST", "/api/drawings", {"symbol": "EURUSD=X", "items": items})[0], 400, items)
        self.assertEqual(len(drawings.load()["EURUSD=X"]), 2)


if __name__ == "__main__":
    unittest.main()

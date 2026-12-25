"""Market data: fetch candles from Yahoo, check them against each other, cache them.

    weekly bars   {"week": "YYYY-MM-DD" (the Monday), "o", "h", "l", "c"}
    4-hour bars   [start (unix seconds), o, h, l, c]              both oldest first

No single Yahoo series can be trusted, so the pairs we rate are built from three:
    weekly   the only long history, but about one close in six is wrong (often it is
             Friday's OPENING price) and some lows are hundreds of pips too deep
    daily    highs and lows are clean but miss the last hours before the New York
             close; closes just repeat the open and are never used
    hourly   the most complete, but only two years exist, and wicks need cleaning
docs/RESEARCH.md has the measurements. Exotics use the weekly series as it comes.
"""

import base64
import datetime as dt
import functools
import gzip
import http.client
import json
import os
import socket
import time
import urllib.parse
import urllib.request
from statistics import median

import netssl
import paths

MAJOR_CCYS = {"USD", "EUR", "GBP", "JPY", "CHF", "AUD", "NZD", "CAD"}
HOST = "query1.finance.yahoo.com"
URL = "/v8/finance/chart/{sym}?interval={iv}&{span}"
HEADERS = {"User-Agent": "Mozilla/5.0", "Accept-Encoding": "gzip"}
# Yahoo starts its weeks on the weekday of period1, so this MUST be a Monday
# (3 Jan 2000). A Saturday start silently cuts every Friday off the candles.
FULL_HISTORY = "period1=946857600&period2={now}"
TWO_YEARS = "range=730d"                 # all the hourly data Yahoo has
REFRESH_FULL_AFTER = 30 * 86400
PATIENCE = 8                             # seconds of silence before asking again; answers take under one
CACHE = 3                                # raise it when cached bars change meaning
UTC = dt.timezone.utc


# ---------------------------------------------------------------- calendar

def week_of(d):
    return d - dt.timedelta(days=d.weekday())


def week_close(monday):
    """FX closes Friday 17:00 New York: 21:00 or 22:00 UTC. Use the later one."""
    return dt.datetime.combine(monday + dt.timedelta(days=4), dt.time(22), UTC)


def last_closed_week(now):
    monday = week_of(now.date())
    return monday if now >= week_close(monday) else monday - dt.timedelta(days=7)


@functools.lru_cache(None)
def _us_summer(year):
    """Daylight saving: second Sunday of March to first Sunday of November. Written
    out because Windows ships no time zone data for Python to read."""
    a, b = dt.datetime(year, 3, 8, 7, tzinfo=UTC), dt.datetime(year, 11, 1, 6, tzinfo=UTC)
    return tuple((d + dt.timedelta(days=(6 - d.weekday()) % 7)).timestamp() for d in (a, b))


def is_open(now):
    """FX trades from Sunday 17:00 to Friday 17:00 New York."""
    return broker(now.timestamp()).weekday() < 5


@functools.lru_cache(20_000)                     # all pairs share the same two years of hours
def broker(ts):
    """New York + 7 hours. The day turns over at the 17:00 New York close, as it does
    on TradingView and on most MT5 servers, so our candles match theirs."""
    t = dt.datetime.fromtimestamp(ts, UTC).replace(tzinfo=None)
    start, end = _us_summer(t.year)
    return t + dt.timedelta(hours=3 if start <= ts < end else 2)


# ---------------------------------------------------------------- symbols

def group_of(symbol):
    base, quote = symbol[:3], symbol[3:6]
    if base in MAJOR_CCYS and quote in MAJOR_CCYS:
        return "major" if "USD" in (base, quote) else "cross"
    return "exotic"


def pip_size(symbol, price):
    if symbol[3:6] == "JPY":
        return 0.01
    return 0.0001 if price < 20 else 0.01


# ---------------------------------------------------------------- fetch

_idle = []                                                     # open connections: (connection, last used)
_quiet_until = 0                                               # after "too many requests"


class Limited(Exception):
    """Yahoo wants fewer requests from this address."""


def _connect():
    proxy = urllib.request.getproxies().get("https")           # the system's own setting
    p = urllib.parse.urlsplit(proxy if "//" in proxy else "//" + proxy) if proxy and not urllib.request.proxy_bypass(HOST) else None
    conn = http.client.HTTPSConnection(p.hostname if p else HOST, (p.port or 80) if p else 443,
                                       timeout=6, context=netssl.make_context())
    if p:
        login = f"{urllib.parse.unquote(p.username)}:{urllib.parse.unquote(p.password or '')}" if p.username else ""
        conn.set_tunnel(HOST, 443, {"Proxy-Authorization": "Basic " + base64.b64encode(login.encode()).decode()} if login else {})
    conn.connect()
    conn.sock.settimeout(PATIENCE)
    return conn


def _get(path):
    """One request. Connections are kept open for the next one, which halves the time it takes."""
    global _quiet_until
    if time.monotonic() < _quiet_until:
        raise Limited("Yahoo Finance is limiting requests")
    while True:
        try:
            conn, used = _idle.pop()
        except IndexError:
            conn = None
        if conn and abs(time.time() - used) > 30:              # it may be dead without telling
            conn.close()
            continue
        reused = conn is not None
        conn = conn or _connect()
        try:
            conn.request("GET", path, headers=HEADERS)
            r = conn.getresponse()
            body = r.read()
        except (http.client.HTTPException, OSError):
            conn.close()
            if reused:                                         # Yahoo had hung up: that is normal
                continue
            raise
        if r.status != 200:
            conn.close()
            if r.status == 429:
                _quiet_until = time.monotonic() + 600
                raise Limited("Yahoo Finance is limiting requests")
            raise RuntimeError(f"Yahoo Finance answered {r.status} {r.reason}")
        _idle.append((conn, time.time()))
        return gzip.decompress(body) if r.headers.get("Content-Encoding") == "gzip" else body


def _fetch(symbol, interval, span):
    path = URL.format(sym=urllib.parse.quote(symbol), iv=interval, span=span)
    for attempt in range(3):
        try:
            return json.loads(_get(path))["chart"]["result"][0]
        except (Limited, socket.gaierror, ConnectionRefusedError):      # trying again at once cannot help
            raise
        except Exception:  # noqa: BLE001 - a hiccup of the network or of Yahoo
            if attempt == 2:
                raise
            time.sleep(1.5 * (attempt + 1))


def _rows(result):
    q = result["indicators"]["quote"][0]
    for i, ts in enumerate(result.get("timestamp") or []):
        o, h, l, c = (q[k][i] for k in ("open", "high", "low", "close"))
        if None not in (o, h, l, c) and min(o, h, l, c) > 0:
            yield ts, o, h, l, c


def _day(ts):
    """Daily and weekly bars are stamped at midnight in London: 23:00 UTC in summer."""
    return (dt.datetime.fromtimestamp(ts, UTC) + dt.timedelta(hours=2)).date()


def short(bar):
    """Seven digits are plenty for a price; Yahoo sends seventeen."""
    return [float(f"{x:.7g}") for x in bar]


# ---------------------------------------------------------------- one series each

def to_weekly(result):
    """Group rows by calendar week. The week in progress arrives as two rows (Monday's
    bar and a live tick), which this merges into one."""
    weeks, rows = {}, list(_rows(result))
    if not rows:
        raise ValueError("no weekly prices")
    if sum(_day(r[0]).weekday() == 0 for r in rows) < 0.9 * (len(rows) - 1):
        raise ValueError("weekly bars do not start on Monday")
    for ts, o, h, l, c in rows:
        k = week_of(_day(ts)).isoformat()
        b = weeks.setdefault(k, {"week": k, "o": o, "h": h, "l": l, "c": c})
        b["h"], b["l"], b["c"] = max(b["h"], h), min(b["l"], l), c
    return [weeks[k] for k in sorted(weeks)]


def to_days(result):
    """{week: [(weekday, open, high, low), ...]}"""
    out = {}
    for ts, o, h, l, _c in _rows(result):
        d = _day(ts)
        out.setdefault(week_of(d).isoformat(), []).append((d.weekday(), o, h, l))
    return out


def to_hours(result, skew=None):
    """([ts, o, h, l, c] rows, skew) with the two faults of the hourly feed undone:
      * some crosses quote every low a few pips too low (AUD/CAD 7.5, year after year).
        Upper and lower wicks should be equally long, so the difference is the error.
      * spreads blow out at the 17:00 New York rollover and leave false wicks. Those
        two hours only reach as far as the hours around them did."""
    rows = [list(r) for r in _rows(result) if broker(r[0]).weekday() < 5]
    if not rows:
        raise ValueError("no hourly prices")
    mid = median(r[4] for r in rows)
    rows = [r for r in rows if 0.4 < r[1] / mid < 2.5 and 0.4 < r[4] / mid < 2.5]
    if skew is None:
        skew = median(min(o, c) - l for _, o, h, l, c in rows) - median(h - max(o, c) for _, o, h, l, c in rows)
    for r in rows:
        top, bot = max(r[1], r[4]), min(r[1], r[4])
        r[2], r[3] = max(r[2] + min(skew, 0), top), min(r[3] + max(skew, 0), bot)
    calm = [broker(r[0]).hour > 1 for r in rows]
    for i, r in enumerate(rows):
        if not calm[i]:
            near = [rows[j] for js in (range(i - 1, max(i - 4, -1), -1), range(i + 1, min(i + 4, len(rows))))
                    for j in [next((j for j in js if calm[j]), None)] if j is not None]
            r[2] = min(r[2], max(r[1], r[4], *(n[2] for n in near)))
            r[3] = max(r[3], min(r[1], r[4], *(n[3] for n in near)))
    return rows, skew


def group(rows, key):
    """Join consecutive bars that share key(ts) into [key, o, h, l, c]."""
    out = {}
    for ts, o, h, l, c in rows:
        b = out.setdefault(key(ts), [key(ts), o, h, l, c])
        b[2], b[3], b[4] = max(b[2], h), min(b[3], l), c
    return [out[k] for k in sorted(out)]


def _slot(ts):
    t = broker(ts)
    return ts - t.hour % 4 * 3600 - t.minute * 60 - t.second


def day_key(ts):
    return broker(ts).date().isoformat()


def week_key(ts):
    return week_of(broker(ts).date()).isoformat()


# ---------------------------------------------------------------- put together

def clean(bars):
    """Return (bars, repaired_weeks). Drops prices wildly off their neighbours and
    widens a high/low that does not contain the open and close."""
    out, repaired = [], []
    for i, b in enumerate(bars):
        near = [x["c"] for x in bars[max(0, i - 3):i] + bars[i + 1:i + 4]]
        if len(near) >= 3 and not 0.6 < b["c"] / median(near) < 1.67:
            repaired.append(b["week"])
            continue
        mid = median(near) if len(near) >= 3 else b["c"]
        o = b["o"] if 0.6 < b["o"] / mid < 1.67 else b["c"]
        top, bot = max(o, b["c"]), min(o, b["c"])
        h = b["h"] if top <= b["h"] < top * 1.35 else top
        l = b["l"] if bot * 0.65 < b["l"] <= bot else bot
        if (o, h, l) != (b["o"], b["h"], b["l"]):
            repaired.append(b["week"])
        out.append({"week": b["week"], "o": o, "h": h, "l": l, "c": b["c"]})
    return out, repaired


def _friday_close(c, after, friday, span):
    """Before hourly data exists: test the weekly close against Friday's own range and
    the next week's open. Cuts closes that are badly wrong from 8.7% to 1.4%."""
    _, fo, fh, fl = friday
    if abs(c - after) <= 0.1 * span:
        return c
    best = min(max(after, fl), fh)
    believable = fl <= c <= fh and abs(c - fo) > 0.03 * span      # not Friday's open
    return (c + best) / 2 if believable else best


def by_week(four):
    """{week: [high, low, late high, late low, close]} from 4-hour candles. "Late" is the
    last candle of each day, the hours that daily and weekly candles leave out."""
    out = {}
    for ts, _o, h, l, c in four:
        w = out.setdefault(week_key(ts), [h, l, 0, float("inf"), c])
        w[0], w[1], w[4] = max(w[0], h), min(w[1], l), c
        if broker(ts).hour == 20:
            w[2], w[3] = max(w[2], h), min(w[3], l)
    return out


def repair(bars, days, hours):
    """Correct weekly bars with the daily series and, where it exists, the hourly one.
    With three witnesses the middle value wins, so one bad source cannot do harm."""
    out, spans = [], []
    for i, b in enumerate(bars):
        o, h, l, c = b["o"], b["h"], b["l"], b["c"]
        d, hr = days.get(b["week"]), hours.get(b["week"])
        after = bars[i + 1]["o"] if i + 1 < len(bars) else None
        if d:
            hi, lo = max(x[2] for x in d), min(x[3] for x in d)
            spans.append(hi - lo)
            span = median(spans[-26:])
            if hr:
                h, l = max(median((h, hi, hr[0])), hr[2]), min(median((l, lo, hr[1])), hr[3])
                if after is not None:
                    c = median((c, after, hr[4]))
                else:                                 # the weekend: Monday's open is not here yet
                    c = (c + hr[4]) / 2 if abs(c - hr[4]) < 0.15 * span else hr[4]
            else:
                if len(d) >= 5:
                    h, l = hi, lo
                else:                                 # a day is missing: allow for it
                    h, l = (h if h - hi < span / 2 else hi), (l if lo - l < span / 2 else lo)
                if after is not None and d[-1][0] == 4:
                    c = _friday_close(c, after, d[-1], span)
        o, h, l, c = short((o, max(h, o, c), min(l, o, c), c))
        out.append({"week": b["week"], "o": o, "h": h, "l": l, "c": c})
    return out


# ---------------------------------------------------------------- cache

def _path(folder, symbol):
    return os.path.join(folder, symbol.replace("=X", "") + ".json")


def _load(folder, symbol):
    c = paths.read_json(_path(folder, symbol), None)
    return c if isinstance(c, dict) and c.get("v") == CACHE and c.get("bars") else None


def cached_weekly(symbol):
    return (_load(paths.CACHE_DIR, symbol) or {"bars": []})["bars"]


def cached_intraday(symbol):
    return (_load(paths.INTRADAY_DIR, symbol) or {"bars": []})["bars"]


def intraday(symbol, now=None, max_age=0):
    """Two years of 4-hour candles, the last one still forming. Fetches only what is
    missing, and nothing at all if the cache is younger than max_age seconds."""
    now = (now or dt.datetime.now(UTC)).timestamp()
    old = _load(paths.INTRADAY_DIR, symbol)
    age = abs(now - old["at"]) if old else 1e9          # abs: from the future, if the computer's clock was wrong
    if age < max_age:
        return old["bars"]
    gap = age if old and abs(now - old["full_at"]) < REFRESH_FULL_AFTER else 1e9
    span = "range=5d" if gap < 3 * 86400 else "range=1mo" if gap < 25 * 86400 else TWO_YEARS
    full = span == TWO_YEARS
    rows, skew = to_hours(_fetch(symbol, "60m", span), None if full else old["skew"])
    bars = [[b[0]] + short(b[1:]) for b in group(rows, _slot)]
    if not full:
        bars = bars[1:]                               # the first may have been cut short
        bars = [b for b in old["bars"] if not bars or b[0] < bars[0][0]] + bars
    paths.write_json(_path(paths.INTRADAY_DIR, symbol),
                     {"v": CACHE, "at": now, "full_at": now if full else old["full_at"], "skew": skew, "bars": bars})
    return bars


def weekly(symbol, now=None):
    """All weekly bars for a pair (the last may still be forming).
    Returns (bars, repaired_weeks, stale): stale is the error if Yahoo failed and this is cache."""
    now = now or dt.datetime.now(UTC)
    old, stale = _load(paths.CACHE_DIR, symbol), None
    full = not old or abs(now.timestamp() - old["full_at"]) > REFRESH_FULL_AFTER \
        or old["bars"][-1]["week"] < (now - dt.timedelta(days=21)).date().isoformat()
    span = FULL_HISTORY.format(now=int(now.timestamp())) if full else "range=3mo"
    try:
        bars = to_weekly(_fetch(symbol, "1wk", span))
        if group_of(symbol) != "exotic":
            bars = repair(clean(bars)[0], to_days(_fetch(symbol, "1d", span)), by_week(intraday(symbol, now)))
        if not full:
            keep = {b["week"]: b for b in old["bars"]}
            keep.update({b["week"]: b for b in bars[1:]})      # the first may be cut short
            bars = [keep[k] for k in sorted(keep)]
        paths.write_json(_path(paths.CACHE_DIR, symbol),
                         {"v": CACHE, "full_at": now.timestamp() if full else old["full_at"], "bars": bars})
    except Exception as e:  # noqa: BLE001 - fall back to what we already have
        if not old:
            raise
        bars, stale = old["bars"], e
    bars, repaired = clean(bars)
    return bars, repaired, stale


def daily_ranges(symbol):
    """[(date, high, low)] for the last year, used to settle journal trades."""
    return [(_day(ts).isoformat(), h, l) for ts, _o, h, l, _c in _rows(_fetch(symbol, "1d", "range=1y"))]

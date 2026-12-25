"""Candles for the chart, built from the same corrected prices the scan uses."""

import datetime as dt

import engine
import market

FRAMES = ("W", "D", "4H")
LIVE_EVERY = 45             # seconds between price requests for one pair
MAX_4H = 1600               # about a year


def candles(symbol, frame, live=False, now=None):
    """{"bars": [[time, open, high, low, close, average, atr], ...], "price": last,
    "support", "resistance"}. time is a date for W and D and unix seconds for 4H. The
    average, ATR and levels are weekly in every frame; D and 4H show the average known
    before that week began. live asks Yahoo for the latest price first, otherwise only
    the cache is read."""
    now = now or dt.datetime.now(market.UTC)
    four = market.cached_intraday(symbol)
    if live and (market.is_open(now) or not four):
        try:
            four = market.intraday(symbol, now, LIVE_EVERY)
        except Exception:  # noqa: BLE001 - keep drawing what we have
            pass
    weeks = _weeks(symbol, four, now)
    price = four[-1][4] if four else weeks[-1]["c"] if weeks else None

    closed = [w for w in weeks if w["week"] <= market.last_closed_week(now).isoformat()]
    own, before = {}, {}                              # week -> (average, ATR)
    for w, f in zip(closed, engine.features(closed)):
        known = (round(f["ema"], 6), f["atr"] and round(f["atr"], 6))
        own[w["week"]] = known
        before[(dt.date.fromisoformat(w["week"]) + dt.timedelta(days=7)).isoformat()] = known

    if frame == "W":
        rows = [([w["week"], w["o"], w["h"], w["l"], w["c"]], own.get(w["week"]) or before.get(w["week"]))
                for w in weeks]
    else:
        if market.group_of(symbol) != "exotic":
            four = _inside(four, {w["week"]: w for w in weeks})
        if frame == "D":
            rows = [(b, before.get(market.week_of(dt.date.fromisoformat(b[0])).isoformat()))
                    for b in market.group(four, market.day_key)]
        else:
            rows = [(b, before.get(market.week_key(b[0]))) for b in four[-MAX_4H:]]
    bars = [[b[0], *market.short(b[1:]), *(line or (None, None))] for b, line in rows]
    support, resistance = engine.swing_levels(closed[-104:], price) if closed else (None, None)
    return {"symbol": symbol, "frame": frame, "bars": bars, "price": price,
            "support": support, "resistance": resistance}


def _weeks(symbol, four, now):
    """Weekly bars, with the week in progress brought up to date."""
    weeks = market.clean(market.cached_weekly(symbol))[0]
    this = (market.last_closed_week(now) + dt.timedelta(days=7)).isoformat()
    for key, o, h, l, c in market.group(four[-60:], market.week_key):
        if key == this:
            if weeks and weeks[-1]["week"] == this:
                b = weeks[-1]
                weeks[-1] = dict(b, h=max(b["h"], h), l=min(b["l"], l), c=c)
            else:
                weeks.append({"week": key, "o": o, "h": h, "l": l, "c": c})
    return weeks


def _inside(four, weeks):
    """No candle may reach past the weekly candle it belongs to."""
    out = []
    for ts, *ohlc in four:
        w = weeks.get(market.week_key(ts))
        out.append([ts] + ([min(max(x, w["l"]), w["h"]) for x in ohlc] if w else ohlc))
    return out

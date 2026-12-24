#!/usr/bin/env python3
"""
FX Weekly Streak Scanner
========================
Finds currency pairs with a streak of >= N consecutive same-direction CLOSED
weekly candles (default N = 3). The still-forming current week is ignored.
A weekly candle is "bullish" if close > open, "bearish" if close < open.

Zero dependencies: pure Python standard library. Data: Yahoo Finance (free, no key).
Run standalone:  python3 scanner.py        -> prints a report + writes results.json
"""

import json
import os
import ssl
import time
import urllib.request
import urllib.parse
import datetime as dt

import indicators
import netssl
import paths

CONFIG_PATH = paths.CONFIG_PATH
RESULTS_PATH = paths.RESULTS_PATH

YAHOO = "https://query1.finance.yahoo.com/v8/finance/chart/{sym}?interval=1wk&range={rng}"

# The 8 "major" currencies. A pair of two of them that includes USD is a classic
# major; two majors without USD is a cross; anything else (EM currency) is exotic.
MAJOR_CCYS = {"USD", "EUR", "GBP", "JPY", "CHF", "AUD", "NZD", "CAD"}


def load_config():
    paths.ensure_config()          # seed data/config.json from shipped defaults on first run
    with open(CONFIG_PATH) as f:
        return json.load(f)


def classify(symbol):
    base, quote = symbol[0:3], symbol[3:6]
    if base in MAJOR_CCYS and quote in MAJOR_CCYS:
        return "major" if "USD" in (base, quote) else "cross"
    return "exotic"


def fetch_weekly(symbol, rng="1y"):
    """Return (closed_candles oldest->newest, current_forming_candle_or_None).

    A weekly candle is treated as CLOSED only once a full 7 days have passed
    since its start date, so the in-progress week is always excluded no matter
    how Yahoo labels it (it sometimes returns the forming week as two bars)."""
    url = YAHOO.format(sym=urllib.parse.quote(symbol), rng=rng)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    ctx = netssl.make_context()
    with urllib.request.urlopen(req, timeout=20, context=ctx) as resp:
        data = json.load(resp)

    result = data["chart"]["result"][0]
    ts = result["timestamp"]
    q = result["indicators"]["quote"][0]
    today = dt.datetime.now(dt.timezone.utc).date()

    closed, forming = [], []
    for i in range(len(ts)):
        o, h, l, c = q["open"][i], q["high"][i], q["low"][i], q["close"][i]
        if None in (o, h, l, c):
            continue
        d = dt.datetime.fromtimestamp(ts[i], dt.timezone.utc).date()
        candle = {"date": d.strftime("%Y-%m-%d"),
                  "o": float(o), "h": float(h), "l": float(l), "c": float(c)}
        if d + dt.timedelta(days=7) <= today:   # week fully finished
            closed.append(candle)
        else:                                   # this week is still forming
            forming.append(candle)

    current = forming[-1] if forming else None  # latest snapshot of the open week
    return closed, current


def candle_dir(candle, doji_pct=0.0):
    """bull / bear / flat. With doji_pct > 0, a candle whose body (|close-open|) is
    smaller than doji_pct of its range (high-low) is treated as 'flat' (a doji) — too
    indecisive to count as bullish or bearish, so it will break a streak."""
    body = candle["c"] - candle["o"]
    rng = candle["h"] - candle["l"]
    if doji_pct > 0 and rng > 0 and abs(body) / rng < doji_pct:
        return "flat"
    if body > 0:
        return "bull"
    if body < 0:
        return "bear"
    return "flat"


def detect_streak(candles, min_streak, doji_pct=0.0):
    """Count consecutive same-direction CLOSED weekly candles at the tail. A doji
    (per doji_pct) breaks the run — including when the latest week is a doji."""
    if len(candles) < min_streak:
        return None
    last_dir = candle_dir(candles[-1], doji_pct)
    if last_dir == "flat":
        return None
    streak = []
    for candle in reversed(candles):
        if candle_dir(candle, doji_pct) == last_dir:
            streak.append(candle)
        else:
            break
    streak.reverse()
    if len(streak) < min_streak:
        return None
    return {"direction": last_dir, "candles": streak}


def detect_tail_run(candles, doji_pct=0.0):
    if not candles:
        return None
    last_dir = candle_dir(candles[-1], doji_pct)
    if last_dir == "flat":
        return None
    n = 0
    for candle in reversed(candles):
        if candle_dir(candle, doji_pct) == last_dir:
            n += 1
        else:
            break
    return {"direction": last_dir, "len": n}


def scan():
    cfg = load_config()
    focus = set(cfg.get("focus", []))
    doji_pct = cfg.get("doji_body_pct", 0.0)
    flagged, watch, errors, universe = [], [], [], []

    for pair in cfg["pairs"]:
        sym = pair["symbol"]
        try:
            candles, current = fetch_weekly(sym, cfg.get("history_range", "1y"))
            if len(candles) < cfg["min_streak"]:
                continue
            cat = classify(sym)
            is_focus = sym in focus
            tail = detect_tail_run(candles, doji_pct)       # current run, any length
            rsi_vals = indicators.rsi_series([c["c"] for c in candles])
            rsi_now = rsi_vals[-1] if rsi_vals else None
            streak = detect_streak(candles, cfg["min_streak"], doji_pct)

            u_flagged, u_score, u_label = False, None, None
            if streak:
                sc = streak["candles"]
                ta = indicators.analyze(candles, streak["direction"],
                                        len(sc), cfg["min_streak"])
                u_flagged = True
                u_score = ta["score"]["total"]
                u_label = ta["score"]["label"]
                flagged.append({
                    "name": pair["name"],
                    "symbol": sym,
                    "category": cat,
                    "focus": is_focus,
                    "direction": streak["direction"],
                    "streak_len": len(sc),
                    "start_date": sc[0]["date"],
                    "end_date": sc[-1]["date"],
                    "candles": sc,
                    "current_week": current,
                    "ta": ta,
                })
            elif tail and tail["len"] == cfg["min_streak"] - 1:
                watch.append({
                    "name": pair["name"], "symbol": sym,
                    "category": cat, "focus": is_focus,
                    "direction": tail["direction"], "run_len": tail["len"],
                })

            # every successfully-scanned pair gets a compact status, so the
            # dashboard search can show ANY pair's current situation.
            universe.append({
                "name": pair["name"], "symbol": sym, "category": cat, "focus": is_focus,
                "direction": tail["direction"] if tail else None,
                "run_len": tail["len"] if tail else 0,
                "rsi": round(rsi_now, 1) if rsi_now is not None else None,
                "last_date": candles[-1]["date"], "last_close": candles[-1]["c"],
                "flagged": u_flagged, "score": u_score, "score_label": u_label,
                "mini": candles[-12:], "current_week": current,
            })
        except Exception as e:  # noqa: BLE001 - one bad pair must not kill the scan
            errors.append({"name": pair["name"], "error": str(e)})
        time.sleep(0.25)  # be polite to Yahoo

    cat_rank = {"major": 0, "cross": 1, "exotic": 2}
    sort_key = lambda x: (not x["focus"], cat_rank[x["category"]],
                          -x["ta"]["score"]["total"], -x["streak_len"], x["name"])
    flagged.sort(key=sort_key)
    watch.sort(key=lambda x: (not x["focus"], cat_rank[x["category"]], x["name"]))
    universe.sort(key=lambda x: x["name"])

    out = {
        "generated_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "min_streak": cfg["min_streak"],
        "default_filter": cfg.get("default_filter", "major"),
        "doji_body_pct": doji_pct,
        "flagged": flagged,
        "watchlist": watch,
        "universe": universe,
        "errors": errors,
    }
    with open(RESULTS_PATH, "w") as f:
        json.dump(out, f, indent=2)
    return out


def print_report(out):
    print(f"\n=== FX WEEKLY STREAK SCAN  ({out['generated_at']}) ===")
    print(f"Trigger: >= {out['min_streak']} consecutive CLOSED weekly candles "
          f"(forming week ignored)\n")
    if not out["flagged"]:
        print("No pairs currently meet the streak condition.")
    for p in out["flagged"]:
        star = "*" if p["focus"] else " "
        arrow = "BEARISH v" if p["direction"] == "bear" else "BULLISH ^"
        sc = p["ta"]["score"]
        rsi = p["ta"]["rsi"]
        atlv = p["ta"]["structure"]["at_level"] or "-"
        dv = p["ta"]["divergence"] or "-"
        print(f"{star} {p['name']:9s} [{p['category']:6s}] {arrow}  {p['streak_len']}w  "
              f"score {sc['total']:3d} ({sc['label']:8s}) | RSI {rsi} | at:{atlv} | div:{dv}")
    if out["watchlist"]:
        print("\nWatchlist (one week away from triggering):")
        for w in out["watchlist"]:
            print(f"  - {w['name']} [{w['category']}]: {w['run_len']}-week {w['direction']} run")
    if out["errors"]:
        print("\nErrors:")
        for e in out["errors"]:
            print(f"  ! {e['name']}: {e['error']}")


if __name__ == "__main__":
    print_report(scan())

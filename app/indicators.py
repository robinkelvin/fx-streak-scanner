#!/usr/bin/env python3
"""
Technical-analysis helpers for the FX Weekly Streak Scanner.
Pure Python standard library (no numpy). All functions work on weekly candles.

A candle is a dict: {"date","o","h","l","c"}.
Everything here supports the core idea: after a 3+ week streak, HOW RIPE is the
reversal? We measure momentum exhaustion (RSI), fading thrust (MACD), how stretched
price is (ATR / EMA), where the market structure sits (support/resistance), and
whether momentum is diverging from price.
"""


# ----- moving averages / oscillators -------------------------------------------

def ema_series(values, period):
    if not values:
        return []
    k = 2 / (period + 1)
    e = values[0]
    out = [e]
    for v in values[1:]:
        e = v * k + e * (1 - k)
        out.append(e)
    return out


def rsi_series(closes, period=14):
    """Wilder's RSI, one value per close (None until warmed up)."""
    n = len(closes)
    out = [None] * n
    if n < period + 1:
        return out
    deltas = [closes[i] - closes[i - 1] for i in range(1, n)]
    avg_gain = sum(d for d in deltas[:period] if d > 0) / period
    avg_loss = sum(-d for d in deltas[:period] if d < 0) / period

    def val(g, l):
        if l == 0:
            return 100.0
        rs = g / l
        return 100 - 100 / (1 + rs)

    out[period] = val(avg_gain, avg_loss)
    for i in range(period + 1, n):
        d = deltas[i - 1]
        g = d if d > 0 else 0.0
        l = -d if d < 0 else 0.0
        avg_gain = (avg_gain * (period - 1) + g) / period
        avg_loss = (avg_loss * (period - 1) + l) / period
        out[i] = val(avg_gain, avg_loss)
    return out


def macd(closes, fast=12, slow=26, signal=9):
    if len(closes) < slow + signal:
        return None
    ef = ema_series(closes, fast)
    es = ema_series(closes, slow)
    line = [ef[i] - es[i] for i in range(len(closes))]
    sig = ema_series(line, signal)
    hist = [line[i] - sig[i] for i in range(len(closes))]
    return {"line": line, "signal": sig, "hist": hist}


def atr(candles, period=14):
    if len(candles) < period + 1:
        return None
    trs = []
    for i in range(1, len(candles)):
        h, l = candles[i]["h"], candles[i]["l"]
        pc = candles[i - 1]["c"]
        trs.append(max(h - l, abs(h - pc), abs(l - pc)))
    a = sum(trs[:period]) / period
    for tr in trs[period:]:
        a = (a * (period - 1) + tr) / period
    return a


# ----- market structure --------------------------------------------------------

def find_swings(candles, width=2):
    """Fractal swing points: a swing high is a bar whose high is the highest within
    +/- `width` bars (swing low symmetric). Returns (highs, lows) as index lists."""
    highs, lows = [], []
    n = len(candles)
    for i in range(width, n - width):
        window = range(i - width, i + width + 1)
        hi = candles[i]["h"]
        lo = candles[i]["l"]
        if all(candles[j]["h"] <= hi for j in window) and \
           any(candles[j]["h"] < hi for j in window if j != i):
            highs.append(i)
        if all(candles[j]["l"] >= lo for j in window) and \
           any(candles[j]["l"] > lo for j in window if j != i):
            lows.append(i)
    return highs, lows


def support_resistance(candles, swing_highs, swing_lows, atr_val):
    """Nearest swing low below price (support) and swing high above (resistance),
    plus whether price is sitting right on a prior level (within ~0.75 ATR)."""
    price = candles[-1]["c"]
    lows = sorted(candles[i]["l"] for i in swing_lows)
    highs = sorted(candles[i]["h"] for i in swing_highs)
    support = max((x for x in lows if x <= price), default=None)
    resistance = min((x for x in highs if x >= price), default=None)

    at_level = None
    tol = (atr_val or 0) * 0.75
    levels = [("support", support), ("resistance", resistance)]
    for kind, lv in levels:
        if lv is not None and tol and abs(price - lv) <= tol:
            at_level = kind
    return {"support": support, "resistance": resistance, "at_level": at_level}


def detect_divergence(candles, rsi_vals, direction, swing_highs, swing_lows, lookback=8):
    """Regular divergence of the CURRENT move against the last prior swing.

    We compare the *current* extreme (the lowest low / highest high of the last
    `lookback` weeks — i.e. the move you're actually looking at) with the most
    recent confirmed swing *before* it. This avoids reporting a stale divergence
    between two old pivots while price has since run far past both.

    Bearish streak -> BULLISH divergence: current price makes a LOWER low than the
      prior swing low, yet RSI holds a HIGHER low (selling losing force).
    Bullish streak -> BEARISH divergence: mirror image.
    """
    n = len(candles)
    if n < 5:
        return None
    recent = [i for i in range(max(0, n - lookback), n) if rsi_vals[i] is not None]
    if not recent:
        return None

    if direction == "bear":
        b = min(recent, key=lambda i: candles[i]["l"])       # current low
        prior = [i for i in swing_lows if i < b and rsi_vals[i] is not None]
        if prior:
            a = prior[-1]                                     # last swing low before it
            if candles[b]["l"] < candles[a]["l"] and rsi_vals[b] > rsi_vals[a]:
                return "bullish"
    else:
        b = max(recent, key=lambda i: candles[i]["h"])       # current high
        prior = [i for i in swing_highs if i < b and rsi_vals[i] is not None]
        if prior:
            a = prior[-1]                                     # last swing high before it
            if candles[b]["h"] > candles[a]["h"] and rsi_vals[b] < rsi_vals[a]:
                return "bearish"
    return None


# ----- the reversal-readiness score -------------------------------------------

def reversal_score(direction, streak_len, min_streak, rsi_now, hist_series,
                   stretch_atr, structure, divergence):
    """0-100, built from transparent components so you can see WHY. Higher = riper
    reversal against the streak."""
    c = {}

    # Momentum exhaustion (RSI at an extreme in the streak direction) -- max 25
    if rsi_now is None:
        c["rsi"] = 0
    elif direction == "bull":   # overbought favours a short reversal
        c["rsi"] = max(0, min(25, (rsi_now - 50) / 30 * 25))
    else:                       # oversold favours a long reversal
        c["rsi"] = max(0, min(25, (50 - rsi_now) / 30 * 25))

    # Overextension from the mean, in ATR units -- max 20
    c["stretch"] = max(0, min(20, abs(stretch_atr) / 3.0 * 20)) if stretch_atr is not None else 0

    # Fading thrust: MACD histogram shrinking over the last 2 weeks -- max 15
    c["macd_fade"] = 0
    if hist_series and len(hist_series) >= 3:
        now, prev = abs(hist_series[-1]), abs(hist_series[-2])
        if prev > 0 and now < prev:
            c["macd_fade"] = min(15, (prev - now) / prev * 15)

    # Extension: how long the streak has run -- max 15
    c["streak"] = min(15, max(0, (streak_len - (min_streak - 1))) * 5)

    # At a prior structure level in the reversal direction -- max 15
    want = "support" if direction == "bear" else "resistance"
    c["structure"] = 15 if structure.get("at_level") == want else 0

    # Momentum divergence -- max 10
    c["divergence"] = 10 if divergence else 0

    total = round(sum(c.values()))
    total = max(0, min(100, total))
    if total >= 80:
        label = "prime"
    elif total >= 60:
        label = "strong"
    elif total >= 40:
        label = "moderate"
    else:
        label = "weak"
    return {"total": total, "label": label,
            "components": {k: round(v) for k, v in c.items()}}


# ----- top-level: compute everything for one pair ------------------------------

def analyze(candles, direction, streak_len, min_streak, chart_weeks=40):
    """candles = full CLOSED weekly series (oldest->newest). Returns the full TA
    bundle for a flagged pair."""
    closes = [c["c"] for c in candles]
    price = closes[-1]

    rsi_vals = rsi_series(closes, 14)
    rsi_now = rsi_vals[-1]
    m = macd(closes)
    hist_series = m["hist"] if m else []
    a = atr(candles, 14)
    ema20 = ema_series(closes, 20)[-1] if len(closes) >= 20 else None
    stretch_pct = (price - ema20) / ema20 * 100 if ema20 else None
    stretch_atr = (price - ema20) / a if (ema20 and a) else None

    highs, lows = find_swings(candles, width=2)
    structure = support_resistance(candles, highs, lows, a)
    divergence = detect_divergence(candles, rsi_vals, direction, highs, lows)

    score = reversal_score(direction, streak_len, min_streak, rsi_now,
                           hist_series, stretch_atr, structure, divergence)

    # a trimmed window for the expandable chart, with swing markers mapped into it
    start = max(0, len(candles) - chart_weeks)
    chart = candles[start:]
    chart_highs = [i - start for i in highs if i >= start]
    chart_lows = [i - start for i in lows if i >= start]

    return {
        "rsi": round(rsi_now, 1) if rsi_now is not None else None,
        "macd_hist": round(hist_series[-1], 6) if hist_series else None,
        "macd_fading": bool(score["components"]["macd_fade"] > 0),
        "atr": a,
        "ema20": ema20,
        "stretch_pct": round(stretch_pct, 2) if stretch_pct is not None else None,
        "stretch_atr": round(stretch_atr, 2) if stretch_atr is not None else None,
        "structure": structure,
        "divergence": divergence,
        "score": score,
        "chart": {"candles": chart, "swing_highs": chart_highs, "swing_lows": chart_lows},
    }

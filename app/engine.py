"""The model. Pure functions on weekly bars: no network, no files, no clock.

Idea being measured: how far is price from its 20-week average, in units of a
normal week's range (ATR)? We call that "stretch". See docs/RESEARCH.md for why
this replaced the old 0-100 reversal score.
"""

import collections
import math
import sys

EMA_WEEKS, ATR_WEEKS, RSI_WEEKS = 20, 14, 14
WARMUP = 60                 # weeks before indicators are trusted
FAR, STRETCHED, NEAR, CALM = 2.5, 2.0, 1.5, 1.0
STREAK = 3                  # weeks in a row
ERAS = (("2001", "2008"), ("2008", "2014"), ("2014", "2020"), ("2020", "9999"))
HOLD = 4                    # weeks
BUCKETS = ((0, 1), (1, 1.5), (1.5, 2), (2, 2.5), (2.5, 99))
COST = {"major": 0.0002, "cross": 0.00035, "exotic": 0.0015}   # round trip, fraction of price


# ---------------------------------------------------------------- features

def candle_dir(bar, doji_pct):
    body, rng = bar["c"] - bar["o"], bar["h"] - bar["l"]
    if rng <= 0 or body == 0 or abs(body) / rng < doji_pct:
        return 0
    return 1 if body > 0 else -1


def features(bars, doji_pct=0.1):
    """One dict per bar, each using only bars up to and including itself."""
    out = []
    ema = bars[0]["c"] if bars else 0
    atr = gain = loss = None
    trs, gains, losses = [], [], []
    run, prev_dir = 0, 0
    for i, b in enumerate(bars):
        c = b["c"]
        if i:
            pc = bars[i - 1]["c"]
            ema += (c - ema) * 2 / (EMA_WEEKS + 1)
            tr = max(b["h"] - b["l"], abs(b["h"] - pc), abs(b["l"] - pc))
            up, dn = max(c - pc, 0), max(pc - c, 0)
            if atr is None:
                trs.append(tr), gains.append(up), losses.append(dn)
                if len(trs) == ATR_WEEKS:
                    atr, gain, loss = (sum(x) / ATR_WEEKS for x in (trs, gains, losses))
            else:
                n = ATR_WEEKS
                atr = (atr * (n - 1) + tr) / n
                gain = (gain * (n - 1) + up) / n
                loss = (loss * (n - 1) + dn) / n
        d = candle_dir(b, doji_pct)
        run = run + 1 if d and d == prev_dir else (1 if d else 0)
        prev_dir = d
        out.append({
            "ema": ema, "atr": atr, "dir": d, "run": run,
            "rsi": None if gain is None else (100.0 if loss == 0 else 100 - 100 / (1 + gain / loss)),
            "stretch": (c - ema) / atr if atr and i >= WARMUP else None,
        })
    return out


def swing_levels(bars, price, width=2):
    """Support and resistance: the nearest swing low below and swing high above price."""
    below, above = [], []
    for i in range(width, len(bars) - width):
        win = bars[i - width:i + width + 1]
        if bars[i]["l"] == min(x["l"] for x in win) and bars[i]["l"] < price:
            below.append(bars[i]["l"])
        if bars[i]["h"] == max(x["h"] for x in win) and bars[i]["h"] > price:
            above.append(bars[i]["h"])
    return max(below, default=None), min(above, default=None)


def rating(group, size, run):
    """How likely a pushed-out pair is to turn back. `run` counts weeks in the
    direction of the stretch. Order of the ratings is what the app ranks by."""
    if group == "exotic" or size < NEAR:
        return None
    if group == "cross" and (size >= FAR or (size >= STRETCHED and run >= STREAK)):
        return "high"
    return "medium" if group == "cross" and size >= STRETCHED else "low"


# ---------------------------------------------------------------- evidence

Event = collections.namedtuple("Event", "week group rating size run side streak_side week1 hold cost")


def events(group, bars, feats):
    """What happened after every past week. week1 and hold are the profit, in ATR, of buying at
    the next open and selling 1 or HOLD weeks later (None: not there yet). side is the bet
    against the stretch and streak_side the one against the streak: 1 buys, -1 sells."""
    out, n = [], len(bars)
    for t in range(WARMUP, n - 1):
        f = feats[t]
        if not f["stretch"]:
            continue
        entry, side = bars[t + 1]["o"], -1 if f["stretch"] > 0 else 1
        week1, hold = ((bars[t + h]["c"] - entry) / f["atr"] if t + h < n else None for h in (1, HOLD))
        out.append(Event(sys.intern(bars[t]["week"]), group,
                         rating(group, abs(f["stretch"]), f["run"] if f["dir"] == -side else 0),
                         abs(f["stretch"]), f["run"], side, -f["dir"], week1, hold, COST[group] * entry / f["atr"]))
    return out


def summarise(evs, side="side"):
    """Mean result with a t-statistic that is honest about overlap: pairs in the
    same week are one cluster, and neighbouring weeks share holding periods."""
    weeks, total, wins, n, cost = {}, 0.0, 0, 0, 0.0
    for e in evs:
        if e.hold is not None:
            v = e.hold * getattr(e, side)
            s = weeks.setdefault(e.week, [0.0, 0])
            s[0] += v
            s[1] += 1
            total, wins, n, cost = total + v, wins + (v > 0), n + 1, cost + e.cost
    if n < 30:
        return {"n": n, "mean": None, "win": None, "t": None, "net": None}
    mean = total / n
    u = [s - mean * k for _, (s, k) in sorted(weeks.items())]
    var = sum(x * x for x in u)
    for lag in range(1, HOLD):
        var += 2 * (1 - lag / HOLD) * sum(a * b for a, b in zip(u[lag:], u))
    t = total / math.sqrt(var) if var > 0 else 0.0
    return {"n": n, "mean": round(mean, 4), "win": round(wins / n, 4), "t": round(t, 2),
            "net": round(mean - cost / n, 4)}


def portfolio(evs, pick, side):
    """Trade every picked signal for one week, 1% risk per ATR, 4% total cap."""
    weeks = {}
    for e in evs:
        w = weeks.setdefault(e.week, [])
        if pick(e):
            w.append(e.week1 * getattr(e, side) - e.cost)
    curve, r, cum, peak, dd = [], [], 0.0, 0.0, 0.0
    for i, k in enumerate(sorted(weeks)):
        x = sum(weeks[k]) * min(1.0, 4 / max(len(weeks[k]), 1))
        cum += x
        peak = max(peak, cum)
        dd = min(dd, cum - peak)
        r.append(x)
        if i % 4 == 0:
            curve.append([k, round(cum, 2)])
    mean = sum(r) / len(r)
    sd = math.sqrt(sum((x - mean) ** 2 for x in r) / len(r)) or 1
    return {"curve": curve, "sharpe": round(mean / sd * math.sqrt(52), 2),
            "yearly": round(mean * 52, 1), "drawdown": round(dd, 1)}


def verdict(stat):
    """edge: profitable after costs and unlikely to be luck. Anything else is not."""
    if stat["mean"] is None:
        return "unknown"
    if stat["net"] > 0 and stat["t"] * stat["net"] / stat["mean"] >= 2:   # t after costs
        return "edge"
    if stat["net"] < 0 and stat["t"] <= -2:
        return "loses"
    return "none"


def build_evidence(evs):
    g10 = [e for e in evs if e.group != "exotic"]
    exo = [e for e in evs if e.group == "exotic"]
    rated = {k: [e for e in g10 if e.rating == k] for k in ("high", "medium", "low")}
    streak = lambda xs: [e for e in xs if e.run >= STREAK]
    rows = {k: summarise(v) for k, v in rated.items()}
    rows.update({
        "streak_only": summarise([e for e in streak(g10) if e.size < NEAR], side="streak_side"),
        "streak": summarise(streak(g10), side="streak_side"),
        "streak_exotic": summarise(streak(exo), side="streak_side"),
        "baseline": summarise([e for e in g10 if e.size < CALM]),
    })
    for r in rows.values():
        r["verdict"] = verdict(r)
    return {
        "from": min((e.week for e in g10), default=None),
        "rows": rows,
        "eras": [{"from": a, "to": b, **{k: summarise([e for e in v if a <= e.week < b])["win"]
                                         for k, v in rated.items()}} for a, b in ERAS],
        "buckets": [dict(summarise([e for e in g10 if a <= e.size < b]), lo=a, hi=b)
                    for a, b in BUCKETS],
        "old_rule": portfolio(g10, lambda e: e.run >= STREAK, "streak_side"),
        "new_rule": portfolio(g10, lambda e: e.rating in ("high", "medium"), "side"),
    }


# ---------------------------------------------------------------- across pairs

def currency_strength(pairs):
    """Average stretch of each major currency against the other seven."""
    tot = {}
    for p in pairs:
        if p["group"] != "exotic" and p["stretch"] is not None:
            for ccy, s in ((p["symbol"][:3], 1), (p["symbol"][3:6], -1)):
                tot.setdefault(ccy, []).append(s * p["stretch"])
    out = [{"ccy": c, "score": round(sum(v) / len(v), 2)} for c, v in tot.items()]
    return sorted(out, key=lambda x: -x["score"])


def concentration(setups, returns):
    """Are these setups really different bets? Returns the currency they share and
    the number of independent bets, from two years of weekly return correlation."""
    n = len(setups)
    if not n:
        return None
    net = {}
    for p in setups:
        for ccy, s in ((p["symbol"][:3], p["side"]), (p["symbol"][3:6], -p["side"])):
            net.setdefault(ccy, [0, 0])
            net[ccy][0 if s > 0 else 1] += 1
    ccy, (buys, sells) = max(net.items(), key=lambda kv: (max(kv[1]), kv[0]))
    series = [{w: r * p["side"] for w, r in returns[p["symbol"]].items()} for p in setups]
    total = 0.0
    for a in series:
        for b in series:
            total += _corr(a, b)
    return {"ccy": ccy, "side": "buy" if buys >= sells else "sell", "count": max(buys, sells),
            "of": n, "bets": round(min(n, max(1.0, n * n / max(total, 1e-9))), 1)}


def _corr(a, b):
    ks = a.keys() & b.keys()
    if len(ks) < 20:
        return 0.0
    x, y = [a[k] for k in ks], [b[k] for k in ks]
    mx, my = sum(x) / len(x), sum(y) / len(y)
    cov = sum((p - mx) * (q - my) for p, q in zip(x, y))
    den = math.sqrt(sum((p - mx) ** 2 for p in x) * sum((q - my) ** 2 for q in y))
    return cov / den if den else 0.0

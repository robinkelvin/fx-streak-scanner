#!/usr/bin/env python3
"""Runs one scan: fetch every pair, build the evidence table, write prices/scan.json.

    python3 scanner.py      prints this week's list in the terminal
"""

import concurrent.futures
import datetime as dt

import engine
import journal
import market
import paths

SCHEMA = 5
LISTS = ("high", "medium", "low", "streak", "quiet", "exotic")     # in ranked order
WORKERS = 6


def load_config():
    paths.ensure_config()
    return paths.read_json(paths.CONFIG_PATH, None) or paths.read_json(paths.DEFAULT_CONFIG_PATH, {})


def sig(x, n=7):
    return None if x is None else float(f"{x:.{n}g}")


def scan_pair(pair, cfg, now):
    symbol = pair["symbol"]
    bars, repaired, stale = market.weekly(symbol, now)
    closed_key = market.last_closed_week(now).isoformat()
    closed = [b for b in bars if b["week"] <= closed_key]
    forming = next((b for b in bars if b["week"] > closed_key), None)
    if len(closed) < engine.WARMUP + 5:
        raise ValueError("not enough history")

    feats = engine.features(closed, cfg.get("doji_body_pct", 0.1))
    f, last, group = feats[-1], closed[-1], market.group_of(symbol)
    recent = closed[-104:]
    noisy = sum(b["week"] in repaired for b in recent) + sum(
        abs(b["o"] - a["c"]) > (a["h"] - a["l"]) for a, b in zip(recent, recent[1:]))
    row = {
        "symbol": symbol, "name": pair["name"], "group": group,
        "price": sig((forming or last)["c"]), "week": last["week"],
        "late": last["week"] < closed_key or stale,
        "run": f["run"], "dir": f["dir"], "stretch": round(f["stretch"], 2),
        "side": -1 if f["stretch"] > 0 else 1,
        "rsi": round(f["rsi"]), "atr": sig(f["atr"]), "ema": sig(f["ema"]),
        "low3": sig(min(b["l"] for b in closed[-3:] + ([forming] if forming else []))),
        "high3": sig(max(b["h"] for b in closed[-3:] + ([forming] if forming else []))),
        "pip": market.pip_size(symbol, last["c"]),
        "noisy": noisy > 10,
    }
    returns = {b["week"]: b["c"] / a["c"] - 1 for a, b in zip(recent, recent[1:])}
    return row, engine.events(group, closed, feats), returns


def classify(p):
    """The list a pair belongs to this week: a reversal rating, or why it has none."""
    if p["group"] == "exotic":
        return "exotic"
    with_move = p["run"] if p["dir"] == -p["side"] else 0
    return engine.rating(p["group"], abs(p["stretch"]), with_move) or (
        "streak" if p["run"] >= engine.STREAK else "quiet")


def usd_rates(pairs):
    """USD value of one unit of each currency, for sizing positions."""
    rates = {"USD": 1.0}
    for p in pairs:
        base, quote = p["symbol"][:3], p["symbol"][3:6]
        if quote == "USD":
            rates[base] = p["price"]
        elif base == "USD":
            rates[quote] = 1 / p["price"]
    return {k: sig(v) for k, v in rates.items()}


def scan(progress=lambda done, total: None):
    cfg, now = load_config(), dt.datetime.now(dt.timezone.utc)
    todo = cfg["pairs"]
    pairs, evs, returns, errors = [], [], {}, []
    with concurrent.futures.ThreadPoolExecutor(WORKERS) as pool:
        jobs = {pool.submit(scan_pair, p, cfg, now): p for p in todo}
        for done, job in enumerate(concurrent.futures.as_completed(jobs), 1):
            p = jobs[job]
            try:
                row, e, r = job.result()
                pairs.append(row)
                evs += e
                returns[row["symbol"]] = r
            except Exception as err:  # noqa: BLE001 - one bad pair must not stop the scan
                errors.append({"name": p["name"], "error": str(err)[:200]})
            progress(done, len(todo))
    if len(pairs) < len(todo) / 2:
        raise RuntimeError(f"only {len(pairs)} of {len(todo)} pairs loaded; keeping the previous scan")

    evidence = engine.build_evidence(evs)
    for p in pairs:
        p["list"] = classify(p)
    pairs.sort(key=lambda p: (LISTS.index(p["list"]), -abs(p["stretch"]), p["name"]))

    monday = market.last_closed_week(now)
    out = {
        "schema": SCHEMA,
        "generated": now.timestamp(),
        "closed_at": market.week_close(monday).timestamp(),
        "next_close": market.week_close(monday + dt.timedelta(days=7)).timestamp(),
        "pairs": pairs,
        "strength": engine.currency_strength(pairs),
        "theme": engine.concentration([p for p in pairs if p["list"] in LISTS[:3]], returns),
        "evidence": evidence,
        "usd": usd_rates(pairs),
        "errors": errors,
    }
    paths.write_json(paths.SNAPSHOT_PATH, out)
    journal.settle_all()
    return out


def is_due(snapshot, now, max_age_hours=6):
    """A scan is due after every weekly close, and when the prices are old."""
    if not snapshot or snapshot.get("schema") != SCHEMA:
        return True
    close = market.week_close(market.last_closed_week(now)).timestamp()
    if snapshot["generated"] < close:
        return True
    if now.weekday() == 5 or (now.weekday() == 4 and now.hour >= 23):
        return False                         # market shut and we already have the close
    return now.timestamp() - snapshot["generated"] > max_age_hours * 3600


if __name__ == "__main__":
    out = scan()
    ev = out["evidence"]["rows"]
    for k, r in ev.items():
        print(f"{k:16s} n={r['n']:6d} mean={r['mean']:+.3f} net={r['net']:+.3f} win={r['win']:.1%} t={r['t']:+.1f} {r['verdict']}")
    print("old rule", {k: v for k, v in out["evidence"]["old_rule"].items() if k != "curve"})
    print("new rule", {k: v for k, v in out["evidence"]["new_rule"].items() if k != "curve"})
    print("eras", out["evidence"]["eras"])
    print("theme", out["theme"])
    for p in out["pairs"]:
        if p["list"] in LISTS[:4]:
            print(f"{p['list']:7s} {p['name']} stretch {p['stretch']:+.2f} run {p['dir'] * p['run']:+d}")
    print("noisy", [p["name"] for p in out["pairs"] if p["noisy"]], "errors", out["errors"])

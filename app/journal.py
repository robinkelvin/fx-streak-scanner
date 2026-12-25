"""The trade journal: saved plans, settled against real daily highs and lows."""

import datetime as dt
import threading
import uuid

import market
import paths

_lock = threading.Lock()
FIELDS = ("symbol", "name", "side", "entry", "stop", "target", "lots", "note")


def load():
    return paths.read_json(paths.JOURNAL_PATH, [])


def add(p):
    side, entry, stop, target = (float(p[k]) for k in ("side", "entry", "stop", "target"))
    if side not in (1, -1) or min(entry, stop, target) <= 0:
        raise ValueError("bad plan")
    if side * (entry - stop) <= 0 or side * (target - entry) <= 0:
        raise ValueError("stop and target must be on opposite sides of the entry")
    row = {"id": uuid.uuid4().hex[:12], "opened": dt.datetime.now(dt.timezone.utc).date().isoformat(),
           "symbol": str(p["symbol"])[:12], "name": str(p["name"])[:12],
           "side": int(side), "entry": entry, "stop": stop, "target": target,
           "lots": float(p.get("lots") or 0), "note": str(p.get("note") or "")[:300],
           "why": str(p.get("why") or "")[:20],
           "status": "open", "closed": None, "exit": None, "r": None}
    with _lock:
        rows = load()
        rows.insert(0, row)
        paths.write_json(paths.JOURNAL_PATH, rows)
    return row


def _close(row, status, when, price):
    risk = row["side"] * (row["entry"] - row["stop"])
    row.update(status=status, closed=when, exit=price,
               r=round(row["side"] * (price - row["entry"]) / risk, 2))


def close(id_, price):
    if price <= 0:
        raise ValueError("bad price")
    with _lock:
        rows = load()
        for r in rows:
            if r["id"] == id_ and r["status"] == "open":
                _close(r, "manual", dt.datetime.now(dt.timezone.utc).date().isoformat(), price)
        paths.write_json(paths.JOURNAL_PATH, rows)


def delete(id_):
    with _lock:
        paths.write_json(paths.JOURNAL_PATH, [r for r in load() if r["id"] != id_])


def settle(row, days):
    """Walk the days after entry. If stop and target both trade on one day we
    cannot know which came first, so we assume the stop."""
    s = row["side"]
    for day, hi, lo in days:
        if day <= row["opened"]:
            continue
        if (lo <= row["stop"]) if s > 0 else (hi >= row["stop"]):
            return _close(row, "stopped", day, row["stop"])
        if (hi >= row["target"]) if s > 0 else (lo <= row["target"]):
            return _close(row, "target", day, row["target"])


def settle_all():
    symbols = {r["symbol"] for r in load() if r["status"] == "open"}
    days = {}
    for s in symbols:
        try:
            days[s] = market.daily_ranges(s)
        except Exception:  # noqa: BLE001 - try again next scan
            pass
    with _lock:
        rows = load()
        for r in rows:
            if r["status"] == "open" and r["symbol"] in days:
                settle(r, days[r["symbol"]])
        paths.write_json(paths.JOURNAL_PATH, rows)

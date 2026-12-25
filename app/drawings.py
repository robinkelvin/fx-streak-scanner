"""Lines the trader has drawn on the charts, one list per pair."""

import threading

import paths

KINDS = {"line": 2, "ray": 2, "level": 1, "zone": 2, "fib": 2}      # points each one needs
MOST = 200                                                          # per pair

lock = threading.Lock()


def _valid(d):
    """{"kind", "at": [[time, price], ...]}, or ValueError, KeyError or TypeError"""
    at = [[float(t), float(price)] for t, price in d["at"]]
    if len(at) != KINDS.get(d["kind"]) or not all(abs(t) < 1e11 and 0 < v < 1e9 for t, v in at):
        raise ValueError("bad drawing")
    return {"kind": d["kind"], "at": at}


def load():
    out = {}
    for symbol, items in paths.read_json(paths.DRAWINGS_PATH, {}, keep=True).items():
        for d in items if isinstance(items, list) else ():
            try:
                out.setdefault(symbol, []).append(_valid(d))
            except (ValueError, KeyError, TypeError):
                paths.log(f"drawings.json: one of {symbol} makes no sense")
    return out


def save(symbol, items):
    """Replace one pair's list."""
    if len(items) > MOST:
        raise ValueError(f"no more than {MOST} drawings per pair")
    rows = [_valid(d) for d in items]
    with lock:
        every = {**load(), symbol: rows}
        paths.write_json(paths.DRAWINGS_PATH, {k: v for k, v in every.items() if v})

"""Opens the app's real window (WebKit on macOS, WebView2 on Windows) with made-up prices and uses it as a
trader would, with real mouse and key presses: a first start, drawing, dragging, typing, both languages.

    python tests/window_test.py [folder for screenshots]        takes under a minute; hands off the mouse"""

import json
import os
import subprocess
import sys
import threading
import time
import traceback

T0 = time.time()
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from common import DATA, ROOT, Yahoo, helpers, memory  # noqa: E402
import webview  # noqa: E402

import desktop  # noqa: E402
import paths  # noqa: E402
import selfupdate  # noqa: E402
import server  # noqa: E402

WINDOWS = sys.platform == "win32"
SHOTS = sys.argv[1] if len(sys.argv) > 1 else None
failed, closing = [], [0]


def check(name, ok, *facts):
    print(f"{'ok    ' if ok else 'FAILED'}  {name}" + "".join(f"  {f}" for f in facts), flush=True)
    if not ok:
        failed.append(name)


# ---------------------------------------------------------------- the page

def js(code):
    """Run JavaScript in the page and return what it returns."""
    out = json.loads(webview.windows[0].run_js("JSON.stringify((() => { try { return { v: (() => {" + code + "})() }; } catch (e) { return { e: e + ' ' + e.stack }; } })())"))
    if "e" in out:
        raise RuntimeError(f"{out['e']} in {code[:200]}")
    return out.get("v")


def until(code, seconds=10):
    end = time.time() + seconds
    while not (v := js(code)):
        if time.time() > end:
            raise TimeoutError(code)
        time.sleep(.05)
    return v


HELP = """
const box = () => host.getBoundingClientRect();
window.T = {
  rows: () => bars[sel + frame].bars, items: () => graph.ink.sheet.items, X: i => graph.chart.timeScale().logicalToCoordinate(i),
  spot: (i, v) => [box().left + T.X(i), box().top + graph.yOf(v)],
  mid: s => { const r = document.querySelector(s).getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; },
  /* highest and lowest candle in view: [number, price] */
  ends() { const s = graph.chart.timeScale().getVisibleLogicalRange(), r = T.rows(), a = Math.max(0, Math.ceil(s.from) + 4), z = Math.min(r.length - 1, Math.floor(s.to)); let hi = a, lo = a;
    for (let i = a; i <= z; i++) { if (r[i][2] > r[hi][2]) hi = i; if (r[i][3] < r[lo][3]) lo = i; } return [[hi, r[hi][2]], [lo, r[lo][3]]]; },
  /* a point on the straight line between two spots that no line of the plan is close to */
  free([ax, ay], [bx, by]) { const own = ["entry", "stop", "target"].map(k => box().top + graph.yOf(+drafts[sel][k]));
    for (let k = 30; k < 70; k++) { const x = ax + (bx - ax) * k / 100, y = ay + (by - ay) * k / 100; if (own.every(v => Math.abs(v - y) > 12)) return [x, y]; } },
};
return 1;"""


# ---------------------------------------------------------------- mouse and keyboard

if WINDOWS:
    import ctypes
    from ctypes import wintypes
    user = ctypes.WinDLL("user32")
    KEYS = {"f": 0x46, "t": 0x54, "h": 0x48, "z": 0x5A, "delete": 0x2E, "escape": 0x1B}

    def handle():
        return user.FindWindowW(None, desktop.TITLE)

    def frame():
        """The window, and the part of the screen it may use, in pixels: left, top, right, bottom"""
        r, free = wintypes.RECT(), wintypes.RECT()
        ctypes.WinDLL("dwmapi").DwmGetWindowAttribute(wintypes.HWND(handle()), 9, ctypes.byref(r), ctypes.sizeof(r))      # without the invisible border
        user.SystemParametersInfoW(0x30, 0, ctypes.byref(free), 0)
        return (r.left, r.top, r.right, r.bottom), (free.left, free.top, free.right, free.bottom)

    def mouse(kind, x, y, right=False, scale=[]):
        scale or scale.append(js("return devicePixelRatio"))
        p = wintypes.POINT(0, 0)
        user.ClientToScreen(wintypes.HWND(handle()), ctypes.byref(p))
        user.SetCursorPos(round(p.x + x * scale[0]), round(p.y + y * scale[0]))
        if kind in ("down", "up"):
            time.sleep(.02)
            user.mouse_event({"down": 8 if right else 2, "up": 16 if right else 4}[kind], 0, 0, 0, 0)

    def key(name, alt=False, command=False):
        held = [0x12] * alt + [0x11] * command                   # Alt, Ctrl
        for k in held + [KEYS[name]]:
            user.keybd_event(k, user.MapVirtualKeyW(k, 0), 1 if k == 0x2E else 0, 0)
        for k in [KEYS[name]] + held[::-1]:
            user.keybd_event(k, user.MapVirtualKeyW(k, 0), 2 | (1 if k == 0x2E else 0), 0)
        time.sleep(.15)

    def picture(name):
        import clr
        clr.AddReference("System.Drawing")
        from System.Drawing import Bitmap, Graphics, Size
        (left, top, right, bottom), _ = frame()
        image = Bitmap(right - left, bottom - top)
        Graphics.FromImage(image).CopyFromScreen(left, top, 0, 0, Size(right - left, bottom - top))
        if SHOTS:
            image.Save(os.path.join(SHOTS, name + ".png"))
        return image.Width, image.Height, lambda x, y: (lambda c: (c.R, c.G, c.B))(image.GetPixel(x, y))
else:
    import AppKit
    import objc
    from PyObjCTools import AppHelper
    from webview.platforms.cocoa import BrowserView
    KEYS = {"f": (3, "f", "ƒ"), "t": (17, "t", "†"), "h": (4, "h", "˙"), "z": (6, "z", "z"), "delete": (51, "\x7f", "\x7f"), "escape": (53, "\x1b", "\x1b")}

    held = [0]

    class NSEvent(objc.Category(AppKit.NSEvent)):
        @classmethod
        def pressedMouseButtons(cls):
            """WebKit asks this about the real mouse, which nobody is holding here."""
            return held[0]

    def native():
        return next(iter(BrowserView.instances.values()))

    def on_main(f):
        """Run f on the thread that owns the window and wait for it."""
        done, out = threading.Event(), []

        def go():
            try:
                out.append(f())
            finally:
                done.set()
        AppHelper.callAfter(go)
        done.wait(10)
        return out[0]

    def frame():
        w = native().window
        flat = lambda r: (r.origin.x, r.origin.y, r.origin.x + r.size.width, r.origin.y + r.size.height)
        return on_main(lambda: flat(w.frame())), on_main(lambda: flat(w.screen().visibleFrame()))

    def mouse(kind, x, y, right=False):
        held[0] = {"down": 2 if right else 1, "up": 0}.get(kind, held[0])
        what = {"down": 3 if right else 1, "up": 4 if right else 2, "move": 6 if held[0] else 5}[kind]

        def go():
            v = native().webview
            e = AppKit.NSEvent.mouseEventWithType_location_modifierFlags_timestamp_windowNumber_context_eventNumber_clickCount_pressure_(
                what, (x, v.frame().size.height - y), 0, AppKit.NSProcessInfo.processInfo().systemUptime(), native().window.windowNumber(), None, 0, 1, 1.0 if held[0] else 0.0)
            {1: v.mouseDown_, 2: v.mouseUp_, 3: v.rightMouseDown_, 4: v.rightMouseUp_, 5: v.mouseMoved_, 6: v.mouseDragged_}[what](e)
        on_main(go)

    def key(name, alt=False, command=False):
        code, plain, typed = KEYS[name]
        flags = (AppKit.NSEventModifierFlagOption if alt else 0) | (AppKit.NSEventModifierFlagCommand if command else 0)

        def front():                                             # someone may have clicked into another program meanwhile
            AppKit.NSApp.activateIgnoringOtherApps_(True), native().window.makeKeyAndOrderFront_(None)
        end = time.time() + 2
        while command and not native().window.isKeyWindow() and time.time() < end:
            on_main(front)
            time.sleep(.1)

        def go():
            for what in (AppKit.NSEventTypeKeyDown, AppKit.NSEventTypeKeyUp):
                AppKit.NSApp.sendEvent_(AppKit.NSEvent.keyEventWithType_location_modifierFlags_timestamp_windowNumber_context_characters_charactersIgnoringModifiers_isARepeat_keyCode_(
                    what, (0, 0), flags, AppKit.NSProcessInfo.processInfo().systemUptime(), native().window.windowNumber(), None, typed if alt else plain, plain, False, code))
        on_main(go)
        time.sleep(.15)

    def picture(name):
        got, box = threading.Event(), []

        def done(image, error):
            box.append(image.TIFFRepresentation())
            got.set()
        AppHelper.callAfter(lambda: native().webview.takeSnapshotWithConfiguration_completionHandler_(None, done))
        got.wait(10)
        rep = AppKit.NSBitmapImageRep.imageRepWithData_(box[0])
        if SHOTS:
            rep.representationUsingType_properties_(AppKit.NSBitmapImageFileTypePNG, None).writeToFile_atomically_(os.path.join(SHOTS, name + ".png"), True)
        size, data, line = rep.samplesPerPixel(), bytes(rep.bitmapData()), rep.bytesPerRow()
        return rep.pixelsWide(), rep.pixelsHigh(), lambda x, y: tuple(data[y * line + x * size:][:3])


def click(x, y, right=False):
    for kind in ("move", "down", "up"):
        mouse(kind, x, y, right)
        time.sleep(.04)
    time.sleep(.15)


def drag(a, b, steps=12):
    mouse("move", *a)
    mouse("down", *a)
    for i in range(1, steps + 1):
        mouse("move", a[0] + (b[0] - a[0]) * i / steps, a[1] + (b[1] - a[1]) * i / steps)
        time.sleep(.016)
    mouse("up", *b)
    time.sleep(.2)


def press(selector):
    click(*js(f"return T.mid({json.dumps(selector)})"))


def items():
    return js("return T.items()")


def saved():
    return {k: v for k, v in paths.read_json(paths.DRAWINGS_PATH, {}).items()}


def sketch(name, wide=118):
    """The window as text, so that it can be looked at in a log."""
    w, h, pixel = picture(name)
    tall, colors = round(wide * h / w / 2.1), set()
    print(f"        {name}: {w} x {h} pixels")
    for row in range(tall):
        line = ""
        for col in range(wide):
            near = [pixel(min(w - 1, int((col + a) * w / wide)), min(h - 1, int((row + b) * h / tall))) for a in (.1, .3, .5, .7, .9) for b in (.1, .3, .5, .7, .9)]
            colors.update(near)
            r, g, b = max(near, key=lambda c: (max(c) - min(c), sum(c)))
            line += "G" if g > r + 60 and g > b else "R" if r > g + 60 and r > b + 40 else "B" if b > r + 60 else " .:-=+*#%@"[min(9, sum(max(near, key=sum)) // 77)]
        print("        |" + line.rstrip())
    return len(colors)


# ---------------------------------------------------------------- the test

def use():
    while not webview.windows:
        time.sleep(.01)
    webview.windows[0].events.shown.wait(60)
    shown = time.time() - T0
    webview.windows[0].events.loaded.wait(60)
    print(f"        window after {shown:.1f} s, with page after {time.time() - T0:.1f} s, engine {js('return navigator.userAgent')}")
    until("return typeof shown === 'string' && !!shown", 90)
    js(HELP)
    print(f"        first start with an empty folder: list and chart after {time.time() - T0:.1f} s")

    # The first screen
    inside, screen = frame()
    check("the whole window is on the screen", all(a >= b - 1 for a, b in zip(inside[:2], screen[:2])) and all(a <= b + 1 for a, b in zip(inside[2:], screen[2:])), inside, screen,
          js("return [innerWidth, innerHeight, devicePixelRatio]"))
    first = js("return [document.querySelector('h1').innerText, document.querySelector('.group.high .pair span:nth-child(2)').firstChild.data, document.querySelectorAll('.pair').length, cur().name]")
    check("the list says which pair to check first", first[1] in first[0] and first[1] == first[3], first)
    painted = js("""const c = graph.chart.takeScreenshot(), d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data, n = { up: 0, down: 0 };
      for (let i = 0; i < d.length; i += 4) { if (d[i] === 8 && d[i + 1] === 153) n.up++; if (d[i] === 242 && d[i + 1] === 54) n.down++; } return n""")
    check("candles are painted", min(painted.values()) > 200, painted)
    until("return !st.scanning")
    check("a pair without prices does not stop the others, and is named", js("return S.pairs.length > 100 && S.errors.length === 1 && document.querySelector('#status').textContent.endsWith('No prices for ' + S.errors[0].name)"),
          js("return [S.pairs.length, S.errors, document.querySelector('#status').textContent]"))
    check("nothing is cut off", js("return document.documentElement.scrollWidth <= innerWidth && [...document.querySelectorAll('.bar, .pens, .dock, .pane')].every(e => { const r = e.getBoundingClientRect(); return r.width > 20 && r.right <= innerWidth + 1 && r.bottom <= innerHeight + 1 })"),
          js("return Object.fromEntries(['nav', '.side', '.bar', '.pens', '.pane', '.dock'].map(s => { const r = document.querySelector(s).getBoundingClientRect(); return [s, [r.left, r.top, r.width, r.height].map(Math.round)] }))"))
    cut = js("""const work = document.querySelector('.work'), boxes = [...document.querySelectorAll('.lv input')], was = boxes.map(b => b.value), bad = [];
      const narrow = b => b.scrollWidth > b.clientWidth;                          /* the browser's own answer; its clientWidth differs between Windows and macOS */
      for (const b of boxes) b.value = '10.67651';
      for (let w = 500; w <= 1200; w += 10) { work.style.width = w + 'px'; if (boxes.some(narrow)) bad.push(w); }
      work.style.width = ''; boxes[0].style.width = '50px'; if (!narrow(boxes[0])) bad.push('not even 50 px is too narrow');
      boxes[0].style.width = ''; boxes.forEach((b, i) => b.value = was[i]); return bad""")
    check("the longest price fits into its box, however wide the window is", not cut, cut)

    # Fibonacci, with its shortcut and two clicks near a high and a low
    (hi, top), (lo, low) = js("return T.ends()")
    a, b = js(f"return [T.spot({hi}, {top}), T.spot({lo}, {low})]")
    key("f", alt=True)
    check("Alt+F picks up the Fibonacci tool", js("return graph.ink.pen") == "fib" and js("return document.querySelector('[data-pen=fib]').getAttribute('aria-pressed')") == "true")
    click(a[0], a[1] - 5), click(b[0], b[1] + 5)
    got, times = items(), js(f"return [T.rows()[{hi}][0], T.rows()[{lo}][0]].map(d => Date.parse(d + 'T00:00Z') / 1000)")
    check("it sticks to the exact high and low", got == [{"kind": "fib", "at": [[times[0], top], [times[1], low]]}], got)
    level = low + (top - low) * .618
    x, y = js(f"return [(T.spot({hi}, {top})[0] + T.spot({lo}, {low})[0]) / 2, T.spot({lo}, {level})[1]]")
    click(x, y, right=True)
    words, want = js("return document.querySelector('#menu').innerText"), f"{level:.{js('return dp(cur())')}f} (Fib 0.618)"
    check("the menu offers the exact 0.618 level", words.count(want) == 2 and "Delete drawing" in words, words.split("\n"))
    sketch("1-fibonacci")
    was = js("return drafts[sel]")
    press("#menu button")
    now = js("return drafts[sel]")
    check("a click puts the target or stop on it", want.split()[0] in (now["target"], now["stop"]) and now != was, now)

    # The other tools
    ends, w, tall = js("return T.ends()"), js("return host.clientWidth - 90"), js("return host.clientHeight - 40")
    left, up = js("const r = host.getBoundingClientRect(); return [r.left, r.top]")
    key("t", alt=True)
    drag((left + w * .15, up + tall * .8), (left + w * .5, up + tall * .45))
    key("h", alt=True)
    click(left + w * .3, up + tall * .3)
    for pen, one, two in (("ray", (.1, .35), (.3, .55)), ("zone", (.55, .2), (.75, .4))):
        press(f"[data-pen={pen}]")
        click(left + w * one[0], up + tall * one[1]), click(left + w * two[0], up + tall * two[1])
    check("line, horizontal line, ray and rectangle", [d["kind"] for d in items()] == ["fib", "line", "level", "ray", "zone"], [d["kind"] for d in items()])
    press("[data-pen=ruler]")
    drag((left + w * .2, up + tall * .7), (left + w * .4, up + tall * .3))
    check("the ruler leaves nothing behind", len(items()) == 5)

    # Moving, deleting, taking back
    before = items()[1]
    ax, ay = js("return T.free(...T.items()[1].at.map(([s, v]) => T.spot(T.rows().findIndex(r => Date.parse(r[0] + 'T00:00Z') / 1000 === s), v)))")
    drag((ax, ay), (ax + 30, ay - 25))
    moved = items()[1]
    check("a drawing can be moved", all(p[0] > q[0] and p[1] > q[1] for p, q in zip(moved["at"], before["at"])), before["at"], moved["at"])
    key("delete")
    check("Delete removes the selected one", [d["kind"] for d in items()] == ["fib", "level", "ray", "zone"])
    key("z", command=True)
    check(("Ctrl" if WINDOWS else "Command") + "+Z brings it back", items()[1:2] == [moved], len(items()))
    key("f", alt=True), key("escape")
    check("Esc puts the tool down", js("return graph.ink.pen") is None)
    press("[data-pen=trash]")
    empty, offer = len(items()), js("return document.querySelector('#toast').innerText")
    press("#undo")
    check("the bin deletes all, and Undo in the message brings all back", empty == 0 and len(items()) == 5, offer)
    press("[data-pen=magnet]")
    until("return cfg.magnet === false")

    # Everything is still there after a restart of the page
    pair, kept = js("return sel"), items()
    end = time.time() + 5
    while saved().get(pair) != kept and time.time() < end:
        time.sleep(.05)
    check("all of it is saved", saved().get(pair) == kept)
    js("setTimeout(() => location.reload(), 0); shown = ''")
    time.sleep(.5)
    until("return typeof shown === 'string' && !!shown", 20)
    js(HELP)
    check("and back after a restart, with the magnet still off", items() == kept and js("return graph.ink.magnet") is False)

    # The trade plan: 1% of 10,000 at risk whatever the stop
    y = js("return host.getBoundingClientRect().top + graph.yOf(+drafts[sel].stop)")
    lots = js("return size(cur(), drafts[sel]).lots")
    away = js("return Math.sign(graph.yOf(+drafts[sel].stop) - graph.yOf(+drafts[sel].entry))")
    drag((left + w * .5, y), (left + w * .5, y + 25 * away))
    plan = js("const z = size(cur(), drafts[sel]); return { ...drafts[sel], ...z, box: document.querySelector('#f-stop').value }")
    check("dragging the stop resizes the trade", plan["lots"] < lots and plan["loss"] <= 100 < plan["loss"] * (plan["lots"] + .011) / plan["lots"] and plan["box"] == plan["stop"], lots, plan)

    # Timeframes, both languages, all views
    for f in ("D", "4H", "W"):
        press(f'[data-f="{f}"]')
        until(f"return shown === sel + '{f}'")
        time.sleep(.3)
        check(f"timeframe {f}", js("return T.rows().length") > 300 and items() == kept, js("return T.rows().length"), "candles")
    for language in ("zh", "en"):
        press("#lang")
        for v in ("pairs", "journal", "evidence", "week"):
            press(f"[data-v={v}]")
            time.sleep(.1)
            words, inside, fits = js("return document.body.innerText"), js("return document.querySelector('#main').innerText.length"), js("return document.documentElement.scrollWidth <= innerWidth && document.documentElement.lang.slice(0, 2)")
            bad = [x for x in ("undefined", "NaN", "null", "{a}", "{b}", "[object") if x in words]
            check(f"{v} in {language}", fits == language and not bad and inside > 60, bad or f"{inside} letters")
        if language == "zh":
            time.sleep(.4)
            sketch("2-chinese")

    # The page keeps asking for news. Its answer may come between pressing and releasing the mouse, and that must not cost the click
    selfupdate.install = lambda: time.sleep(1) or {"ok": True, "quit": False}
    js("window.hits = []; document.addEventListener('click', e => hits.push(e.target.closest('button')?.id || e.target.closest('button')?.dataset.v), true); upd = { update_available: true, latest: '9.9.9' }; shell()")
    for what in ("[data-v=journal]", "[data-v=week]", "#lang", "#lang", "#upd"):
        x, y = js(f"return T.mid({json.dumps(what)})")
        mouse("move", x, y), mouse("down", x, y), time.sleep(.05)
        js("shell()")
        mouse("up", x, y), time.sleep(.2)
    check("no click gets lost while the page asks for news", js("return hits") == ["journal", "week", "lang", "lang", "upd"], js("return hits"))
    busy = js("shell(); const b = document.querySelector('#upd'); return [b.textContent, b.disabled]")
    until("const b = document.querySelector('#upd'); return !b.disabled && b.textContent.includes('9.9.9')")
    check("the update button says what it is doing, and only then takes another click", busy == ["Opening download…", True], busy)
    js("upd = null; shell()")

    # What rarely happens: nothing may stop the page, and no text may be missing
    bad = js(r"""const copy = o => JSON.parse(JSON.stringify(o)), was = { S, J, st, upd, LANG, view }, bad = [];
      const trade = (status, r) => ({ id: status, symbol: "EURUSD=X", name: "EUR/USD", side: 1, entry: 1.1, stop: 1.09, target: 1.12, lots: .1, note: "n", why: "high", opened: "2026-12-01", status, closed: r == null ? null : "2026-12-10", exit: r == null ? null : 1.1, r });
      const states = {
        "first scan": () => { S = null; st.scanning = true; }, "first scan, offline": () => { S = null; st.error = "offline"; }, scanning: () => { st.scanning = true; }, limited: () => { st.error = "limited"; }, failed: () => { st.error = "<b>x</b>"; },
        "nine pairs missing": () => { S.errors = S.pairs.slice(0, 9); }, "no rates": () => { S.usd = { USD: 1 }; }, "old prices": () => S.pairs.forEach(p => { p.late = true; p.noisy = 3; p.run = p.dir = 0; }),
        "nothing to do": () => S.pairs.forEach(p => { p.list = "quiet"; }), "one medium": () => S.pairs.forEach((p, i) => { p.list = i ? "streak" : "medium"; }), "one theme": () => { S.theme = { ccy: "JPY", side: "sell", count: 5, of: 6 }; },
        "no evidence": () => Object.values(S.evidence.rows).forEach(r => { r.win = r.net = r.t = null; }), trades: () => { J = [trade("open", null), trade("target", 2), trade("stopped", -1), trade("manual", 0)]; },
        update: () => { upd = { update_available: true, latest: "9.9.9" }; }, "no update": () => { upd = { update_available: false, current: "9.9.8" }; },
      };
      for (const [name, change] of Object.entries(states)) for (LANG of ["en", "zh"]) for (view of ["week", "pairs", "journal", "evidence"]) {
        S = copy(was.S); J = []; upd = null; st = { ...was.st, scanning: false, error: null }; change();
        try { render(); const odd = /undefined|NaN|null|Infinity|\{\w\}|\[object|&#/.exec(document.body.innerText); if (odd) bad.push([name, LANG, view, odd[0]]); } catch (e) { bad.push([name, LANG, view, String(e)]); }
      }
      ({ S, J, st, upd, LANG, view } = was); render(); return bad""")
    check("nothing that rarely happens stops the page", not bad, bad)
    said = js("const rate = S.usd.JPY, mine = cfg.currency; cfg.currency = 'JPY'; delete S.usd.JPY; sized(); const said = $('#out').innerText; S.usd.JPY = rate; cfg.currency = mine; sized(); return said")
    check("without an exchange rate it does not guess the lots", "JPY" in said and not any(c.isdigit() for c in said), said)

    # Finding a pair, saving a plan with a hostile note, and the journal
    press("[data-v=pairs]"), press("#q")
    js("const q = document.querySelector('#q'); q.value = 'eur/usd'; q.dispatchEvent(new Event('input', { bubbles: true }))")
    press("tr[data-s] td:nth-child(3)")
    until("return shown === 'EURUSD=XW'")
    js("const n = document.querySelector('#f-note'); n.value = '<img src=x onerror=alert(1)><b>why</b>'; n.dispatchEvent(new Event('input', { bubbles: true }))")
    press("#save")
    until("return J.length === 1")
    press("[data-v=journal]")
    check("a note is shown as text, never as code", js("return !main.querySelector('td img, td b') && main.innerText.includes('<img src=x onerror=alert(1)><b>why</b>')"))
    press("[data-ask^=c]"), press("[data-close]")
    until("return J[0].status === 'manual'")
    press("[data-ask^=d]"), press("[data-del]")
    until("return !J.length")
    check("a plan can be saved, closed and deleted", paths.read_json(paths.JOURNAL_PATH, None) == [])

    # In a narrower window the text needs more lines, and WebKit does not always move what is below it
    press("[data-v=week]")
    until("return !!document.querySelector('.canvas canvas')")
    time.sleep(.5)
    js("document.querySelector('#out p').textContent = 'a '.repeat(500)")
    size, seen = (webview.windows[0].width, webview.windows[0].height), []
    for less in (40, 0):
        webview.windows[0].resize(size[0] - less, size[1])
        time.sleep(.5)
        seen.append(js("const p = document.querySelector('#out p').getBoundingClientRect(); return [p.height, document.querySelector('.save').getBoundingClientRect().top - p.bottom]"))
    check("a narrower window hides no text", seen[0][0] > seen[1][0] > 150 and min(gap for _, gap in seen) >= 0, seen)
    js("sized()")

    # Smoothness and memory
    js("window.beats = []; let last = performance.now(); (function beat() { if (!window.beats) return; const n = performance.now(); beats.push(n - last); last = n; requestAnimationFrame(beat); })()")
    for i in range(3):
        drag((left + w * .3, up + tall * .5), (left + w * .7, up + tall * .5), 30), drag((left + w * .7, up + tall * .5), (left + w * .3, up + tall * .5), 30)
    beats = sorted(js("const b = beats; window.beats = null; return b"))
    check("the chart moves smoothly", beats[len(beats) // 2] < 40 and beats[int(len(beats) * .95)] < 120, f"{1000 / beats[len(beats) // 2]:.0f} pictures per second, 19 of 20 within {beats[int(len(beats) * .95)]:.0f} ms")
    until("return !st.scanning")
    before, real, asked = (memory(os.getpid()), memory(*helpers(os.getpid())), js("return document.querySelectorAll('*').length")), server.bars, []
    server.bars = lambda query: asked.append(query) or real(query)
    js("""window.round = 0; (async () => { const l = S.pairs.map(p => p.symbol).slice(0, 28);
      for (; round < 200; round++) { pick(l[round % l.length]); if (round % 5 === 0) document.querySelector(`[data-f="${['W', 'D', '4H'][round % 3]}"]`).click(); if (round % 20 === 0) { go('evidence'); go('week'); } await new Promise(r => setTimeout(r, 40)); }
      document.querySelector('[data-f=W]').click(); })().catch(e => { window.round = String(e.stack); })""")
    end = time.time() + 60
    while js("return round") != 200 and time.time() < end:
        time.sleep(.05)
    late = time.time()
    while js("return shown !== sel + 'W'") and time.time() < late + 10:
        time.sleep(.05)
    late = time.time() - late
    time.sleep(1)
    after = memory(os.getpid()), memory(*helpers(os.getpid())), js("return document.querySelectorAll('*').length")
    check("200 quick changes of pair", js("return round") == 200 and js("return shown === sel + 'W'") and late < 2 and after[0] - before[0] < 80 and after[2] < before[2] * 1.3,
          f"last chart after {late:.1f} s, {len(asked)} charts asked for, app {before[0]} -> {after[0]} MB, web page {before[1]} -> {after[1]} MB, elements {before[2]} -> {after[2]}")

    # The diary must be clean up to here. Then try to break the page's own rules.
    with open(paths.LOG_PATH, encoding="utf-8") as f:
        log = f.read()
    print("        " + "\n        ".join(log.splitlines()[:6]))
    check("no errors in the page or the window", "error" not in log and "window:" not in log, [x for x in log.splitlines() if "error" in x or "window:" in x][:5])
    js("""window.tricks = {}; setTimeout(() => { const s = document.createElement('script'); s.textContent = 'window.tricks.inline = 1'; document.body.append(s);
      const d = document.createElement('div'); d.innerHTML = '<img src=x onerror="window.tricks.handler = 1">'; document.body.append(d);
      const e = document.createElement('script'); e.src = 'https://example.com/x.js'; e.onload = () => { tricks.outside = 1; }; document.body.append(e);
      fetch('https://example.com/').then(() => { tricks.request = 1; }, () => { tricks.refused = 1; });
      const u = document.createElement('script'); u.textContent = ''; try { new Function('return 1')(); tricks.eval = 1; } catch { tricks.noEval = 1; } }, 0)""")      # later, because Windows lets run_js itself do anything
    time.sleep(1)
    check("foreign code cannot run and nothing can be sent out", js("return tricks") == {"refused": 1, "noEval": 1}, js("return tricks"))
    if WINDOWS:
        start = time.time()
        second = subprocess.run([sys.executable, os.path.join(ROOT, "app", "desktop.py")], env={**os.environ, "FXS_DATA_DIR": DATA}, timeout=30)
        check("starting it twice shows the first window", second.returncode == 0, f"{time.time() - start:.1f} s")


def run():
    try:
        use()
    except BaseException:  # noqa: BLE001
        traceback.print_exc()
        failed.append("the test itself")
        with open(paths.LOG_PATH, encoding="utf-8") as f:
            print("app.log:", f.read()[-3000:])
        try:
            sketch("0-failed")
        except Exception:  # noqa: BLE001
            traceback.print_exc()
    closing[0] = time.time()
    webview.windows[0].destroy()


def leave():
    """Instead of the app's own way out, which always reports success."""
    check("the window closes", closing[0] and time.time() - closing[0] < 5, f"{time.time() - closing[0]:.1f} s")
    print(f"\n{'FAILED: ' + ', '.join(failed) if failed else 'all fine'}  ({time.time() - T0:.0f} s)", flush=True)
    os._exit(bool(failed))


if __name__ == "__main__":
    if not WINDOWS:
        import Quartz
        if (Quartz.CGSessionCopyCurrentDictionary() or {}).get("CGSSessionScreenIsLocked") or Quartz.CGDisplayIsAsleep(Quartz.CGMainDisplayID()):
            sys.exit("The screen is locked or asleep, and macOS draws nothing then. Unlock it and try again.")
    if SHOTS:
        os.makedirs(SHOTS, exist_ok=True)
    Yahoo().unknown = {"USDTHB=X"}
    server.leave = leave
    threading.Thread(target=run, daemon=True).start()
    threading.Timer(240, lambda: (print("FAILED: took too long", flush=True), os._exit(2))).start()
    desktop.main()

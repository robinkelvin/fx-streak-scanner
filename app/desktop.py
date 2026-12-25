#!/usr/bin/env python3
"""The app: one window, WebView2 on Windows and WebKit on macOS. The page and its data come
from a small server inside this program that only this window can talk to."""

import logging
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import webview

import paths
import server

TITLE = "FX Streak Scanner"
NO_WEBVIEW2 = """The app has opened in your web browser, because Microsoft Edge WebView2 is missing on this computer.
Keep this message open while you use the app. OK closes the app.
For the normal window, install the free WebView2 Runtime from developer.microsoft.com/microsoft-edge/webview2

这台电脑没有安装 Microsoft Edge WebView2，所以程序改在浏览器里打开了。
使用期间请不要关闭这个提示，点“确定”会退出程序。
想用正常的窗口，请到上面的微软网址免费安装 WebView2 Runtime。"""


def open_already():
    """Windows: is this version already running with the same data? Then show that window.
    (macOS never starts an app twice.)"""
    import ctypes
    import hashlib
    kernel, user = ctypes.WinDLL("kernel32", use_last_error=True), ctypes.windll.user32
    mine = hashlib.sha256(f"{paths.DATA_DIR}|{paths.version()}".encode()).hexdigest()[:16]
    kernel.CreateMutexW(None, False, f"FXStreakScanner-{mine}")      # exists for as long as we run
    if ctypes.get_last_error() != 183:                               # ERROR_ALREADY_EXISTS
        return False
    window = user.FindWindowW(None, TITLE)
    if user.IsIconic(window):
        user.ShowWindow(window, 9)                                   # SW_RESTORE
    user.SetForegroundWindow(window)
    return True


def has_webview2():
    """Without it pywebview falls back to Internet Explorer, which cannot show the page."""
    try:
        from webview.platforms import winforms
        return winforms.is_chromium
    except Exception as e:  # noqa: BLE001 - no usable .NET either
        paths.log(f"no window: {e!r}")
        return False


def place():
    """Size and position of the window. Not every screen has room for 1280 x 840: a laptop at 150% scaling
    offers 1280 x 680. pywebview centres the window by itself on macOS, but not on Windows."""
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes
        user, r = ctypes.windll.user32, wintypes.RECT()
        user.SystemParametersInfoW(0x30, 0, ctypes.byref(r), 0)      # SPI_GETWORKAREA: without the taskbar
        scale = user.GetDpiForSystem() / 96
        left, top, w, h = (int(v / scale) for v in (r.left, r.top, r.right - r.left, r.bottom - r.top))
        width, height = min(1280, w), min(840, h)
        return {"width": width, "height": height, "x": left + (w - width) // 2, "y": top + (h - height) // 2}
    from AppKit import NSScreen, NSWindow, NSWindowStyleMaskTitled
    free = NSScreen.mainScreen().visibleFrame()                      # without menu bar and Dock
    size = NSWindow.contentRectForFrameRect_styleMask_(free, NSWindowStyleMaskTitled).size
    return {"width": min(1280, int(size.width)), "height": min(840, int(size.height))}


class Diary(logging.Handler):
    """What goes wrong inside the window library belongs in app.log too."""

    def emit(self, record):
        paths.log(f"window: {record.getMessage()}" + (f" {record.exc_info[1]!r}" if record.exc_info else ""))


def main():
    windows = sys.platform == "win32"
    if windows and open_already():
        return
    paths.ensure_config()
    logging.getLogger("pywebview").addHandler(Diary(logging.ERROR))
    paths.log(f"version {paths.version()} started on {sys.platform} {'.'.join(map(str, sys.getwindowsversion()[:3])) if windows else os.uname().release}")
    url = f"http://127.0.0.1:{server.start_background()}/?key={server.KEY}"
    if windows and not has_webview2():
        import ctypes
        import webbrowser
        webbrowser.open(url)
        ctypes.windll.user32.MessageBoxW(None, NO_WEBVIEW2, TITLE, 0x40)
    else:
        spot = place()
        webview.create_window(TITLE, url, **spot, min_size=(min(980, spot["width"]), min(640, spot["height"])), background_color="#121212")
        webview.start()                                              # until the window is closed
    server.leave()


if __name__ == "__main__":
    main()

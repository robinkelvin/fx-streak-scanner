#!/usr/bin/env python3
"""
FX Streak Scanner — desktop app entry point.

Opens a native application window (via pywebview: WebView2 on Windows, WKWebView on
macOS) that shows the dashboard. The dashboard is served locally in-process on
127.0.0.1, so there is no browser tab and no visible "localhost" — just the app window.
PyInstaller freezes this plus Python into a single installable app.
"""

import os
import sys

# Make sibling modules importable both in dev and when frozen.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import webview            # pywebview

import paths
import server


def main():
    paths.ensure_config()
    port = server.start_background(host="127.0.0.1")
    webview.create_window(
        "FX Streak Scanner • Weekly Reversal Radar",
        f"http://127.0.0.1:{port}/",
        width=1280,
        height=840,
        min_size=(980, 640),
        background_color="#0a0a0c",
    )
    webview.start()       # blocks until the window is closed


if __name__ == "__main__":
    main()

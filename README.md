# KKBlue

A desktop app for weekly FX traders. It ranks currency pairs by how likely they are to reverse on
the weekly chart, based on how often similar setups turned back since 2001. English and 中文.
Up to version 2 it was called FX Streak Scanner.

> ⬇️ **Download:** [latest release](https://github.com/robinkelvin/kkblue/releases/latest)
> — one installer, nothing else to set up. &nbsp; 📄 **Guide (PDF):**
> [docs/KKBlue-Install-Guide.pdf](docs/KKBlue-Install-Guide.pdf)

- **This week**: a numbered list, best reversal chance first, with the reasons for each rating.
- **Chart**: weekly, daily and 4-hour candles that zoom and scroll like TradingView, with the 20-week
  average, support and resistance.
- **Drawing tools**: Fibonacci retracement, trend line, ray, horizontal line, rectangle and ruler.
- **Trade plan**: drag the entry, stop and target on the chart, or right-click a price. Lots, money at
  risk and reward to risk follow as you drag.
- **TradingView button**: opens the same pair and timeframe on your own TradingView account.
- **All pairs**: 113 pairs, searchable and sortable.
- **Journal**: save a plan and the app checks daily highs and lows to record the result.
- **Evidence**: the track record behind every label, recalculated on each scan.
- **Free**: Yahoo Finance prices, checked against each other for errors. No key, no account. Your data
  stays on your computer.

---

## Install (one click)

Grab the file for your OS from the **[latest release](https://github.com/robinkelvin/kkblue/releases/latest)**:

### Windows
1. Download **`KKBlue-Setup-<ver>.exe`**.
2. Run it. It installs per-user (no admin) and adds Start-Menu/desktop shortcuts, with an
   optional **"start at login"** checkbox so it runs quietly on your always-on laptop.
3. Launch **KKBlue** — the app window opens and loads the scan.

> Windows SmartScreen may warn about an unknown publisher (the app isn't code-signed).
> Click **More info → Run anyway**.

### macOS
1. Download **`KKBlue-macos-<ver>.zip`**, unzip it, drag **KKBlue.app** to **Applications**.
2. Double-click it; macOS says it "could not verify… is free of malware" — click **Done**.
3. Open **System Settings → Privacy & Security**, scroll to the bottom, click **Open Anyway**
   next to "KKBlue.app was blocked", and confirm. One-time step (the app isn't
   signed with a paid Apple certificate); after it, open it normally.

> On older macOS the right-click → **Open** → **Open** shortcut also works; on macOS Sequoia
> (15) and later you need the **Open Anyway** button in Privacy & Security.

Your settings and scan history live in a per-user folder
(`%LOCALAPPDATA%\FXStreakScanner` on Windows, `~/Library/Application Support/FXStreakScanner`
on macOS), so **updates and reinstalls never touch your config**. The folder still has the app's
first name, so that nobody loses their files.

### In-app updates
The app checks GitHub for a newer release on launch. When one exists, the sidebar shows
**Update to X** — click it and the app downloads and runs the new installer (on macOS it
opens the download page). Turn it off with `"auto_update": false` in your `config.json`.

Coming from version 2, called FX Streak Scanner? On Windows the update replaces it. On a Mac, delete
the old **FX Streak Scanner.app** once **KKBlue.app** is in Applications. Your settings are kept.

---

## Drawing on the chart

| Tool | How | Windows | Mac |
|---|---|---|---|
| Fibonacci retracement | Click where the move starts, then where it ends | `Alt+F` | `⌥F` |
| Trend line, ray | Click two points, or drag | `Alt+T` (trend line) | `⌥T` |
| Horizontal line | Click once | `Alt+H` | `⌥H` |
| Rectangle, ruler | Click two corners, or drag | | |

- Points stick to the open, high, low and close of a candle. The magnet button turns that off, and
  holding `Ctrl` (`⌘` on a Mac) switches it for one point.
- Right-click a Fibonacci level or a line to put the target, stop or entry on exactly that price.
- Click a drawing to select it, drag it to move it, drag its round ends to change it. `Delete` removes
  it, `Ctrl+Z` (`⌘Z`) takes back the last change, `Esc` puts the tool away.
- Drawings are saved for each pair and show on the weekly, daily and 4-hour chart.

---

## How it decides

**Stretch** is the distance between the last weekly close and the 20-week average, measured in
ATR (one normal week's range). Only closed weeks count. A week closes on Friday at 22:00 UTC.

| Rating | Rule | Turned back after 4 weeks |
|---|---|---|
| High | Cross 2.5+ ATR out, or 2+ ATR out with a 3+ week streak | 59% |
| Medium | Any other cross 2+ ATR out | 56% |
| Low | USD major 1.5+ ATR out, or cross 1.5 to 2 ATR out | 52% |
| Streak only | 3+ weeks one way, still near the average | 51%, a coin flip |
| Exotics | No rating | Betting on reversals lost money |

Version 2 ranked streaks with a 0 to 100 reversal score. Testing showed that score predicted
nothing, so it is gone. Method, numbers and reasons for doubt: [docs/RESEARCH.md](docs/RESEARCH.md).

> **Chinese yuan:** we use the **onshore CNY** (USD/CNY, EUR/CNY, CNY/JPY, …). The offshore
> **CNH** has no free weekly data on Yahoo, but onshore CNY tracks it within ~0.3%.

---

## Configure — `config.json`

Everything you'd want to tune lives in your per-user `config.json` (no code edits):

| Key | Meaning |
|-----|---------|
| `pairs` | Which pairs to scan (Yahoo symbol + display name). Add/remove freely, but keep the dollar pairs you need for sizing: USD/JPY, for example, if you trade EUR/JPY or have a yen account. |
| `doji_body_pct` | A week whose body is smaller than this fraction of its range is a doji and breaks the streak. Default **0.1** (10%); set **0** to disable. |
| `rescan_hours` | How often it refreshes prices. It also scans right after each weekly close. Default **6**. |
| `port` | Local port the app's in-process server binds (127.0.0.1 only). Default **8777**. |
| `auto_update` | Check GitHub for a newer version on launch. Default **true**; set **false** to pin. |
| `update_repo` | Which GitHub repo to update from. Default **robinkelvin/kkblue**. |

Changes to `pairs` and `doji_body_pct` count from the next refresh, the others after a restart.

---

## Safety and privacy

- The app talks to Yahoo Finance for prices and to GitHub for updates, nothing else. No account, no
  tracking. Plans, drawings and settings stay in the per-user folder.
- The window gets its data from a small server inside the app. It listens on this computer only and
  answers nobody who does not have the key it makes up at each start.
- An update is only opened if its size and SHA-256 checksum match what GitHub lists for the release.
- Every push is tested on real Windows and macOS machines and read by GitHub's code scanner. The
  packages that go into the app are pinned by checksum.

If something goes wrong, `app.log` in the per-user folder says what.

---

## Run from source (developers)

The scan engine is pure Python 3 standard library — no dependencies — so you can run the
app in a browser without building anything:

```bash
python3 app/server.py      # prints the address to open in your browser
python3 app/scanner.py     # one-shot report in the terminal, no server
```

The **native window** needs `pywebview` (`pip install pywebview`):

```bash
pip install pywebview
python3 app/desktop.py      # opens the app window
```

### Tests

They use made-up prices and need no internet.

```bash
python3 -m unittest discover tests     # rules, security, bad days, speed
python3 tests/window_test.py           # opens the real window and uses it with mouse and keyboard
python3 tests/app_test.py              # installs and starts the finished app from dist/
```

### Build the installers

PyInstaller freezes the app, Inno Setup makes the Windows installer. The exact steps are in
[.github/workflows/build.yml](.github/workflows/build.yml), which runs all tests and builds both
installers for every push. `packaging/lock.py` updates the list of packages and their checksums.

### Releases (CI)

Push a version tag. GitHub Actions tests and builds everything again, then publishes the Windows
installer and the macOS zip as a release. What is new goes into `docs/releases/v3.0.1.md`.

```bash
echo -n 3.0.1 > app/version.txt     # and commit it
git tag v3.0.1 && git push origin v3.0.1
```

---

## How it works (files)

Shipped code and your data are kept apart, so an update replaces the whole app without
touching your settings.

```
kkblue/
├─ app/                 ← CODE (bundled into the app / replaced on update)
│  ├─ desktop.py        Native-window entry (pywebview) — the packaged app runs this.
│  ├─ market.py         Prices: download, cross-check and repair, day and week boundaries, cache.
│  ├─ chart.py          Candles for the chart, from the same repaired prices.
│  ├─ engine.py         The model: indicators, evidence, currency strength. No I/O.
│  ├─ scanner.py        Runs a scan and writes prices/scan.json. Runnable alone.
│  ├─ journal.py        Saved plans and how they ended.
│  ├─ drawings.py       Saved drawings.
│  ├─ server.py         Local server (127.0.0.1 only) and background scans.
│  ├─ ui/               The interface: plain HTML, CSS and JavaScript.
│  ├─ selfupdate.py     Checks GitHub, verifies and launches the new installer (in-app update).
│  ├─ paths.py          Resolves code vs. data (dev folder, or per-user app-data when frozen).
│  ├─ config.default.json  Shipped defaults — copied to your config on first run only.
│  └─ version.txt       App version (bump before each release).
├─ tests/               ← Rules, security, bad days, speed, the real window, the finished app.
├─ docs/RESEARCH.md     ← What was tested and what it showed.
├─ packaging/           ← PyInstaller spec, and the packages with their checksums.
├─ windows/installer.iss← Inno Setup script (wraps the Windows build into the installer).
├─ .github/workflows/   ← CI: tests, installers, code scan, releases.
└─ data/                ← dev-mode data dir (config, prices, journal, drawings); frozen app uses a per-user folder.
```

Charts use TradingView's open-source [Lightweight Charts](https://github.com/tradingview/lightweight-charts)
(Apache 2.0, © TradingView, Inc.), bundled in `app/ui`. The app is not affiliated with TradingView.

On a fresh install, `config.json` is seeded from `app/config.default.json` the first time
it runs — so a new install works out of the box and an existing one keeps your settings.

Not financial advice. Past results do not predict future ones.

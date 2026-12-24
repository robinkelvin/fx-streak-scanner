# FX Weekly Streak Scanner 📈

A **native desktop app** that finds currency pairs on a **streak of N+ consecutive
same-direction closed weekly candles** (your reversal setup) — so you know which pairs
to pull up and mark your own Fibonacci on for the following Monday.

> ⬇️ **Download:** [latest release](https://github.com/robinkelvin/fx-streak-scanner/releases/latest)
> — one installer, nothing else to set up. &nbsp; 📄 **Guide (PDF):**
> [docs/FX-Streak-Scanner-Install-Guide.pdf](docs/FX-Streak-Scanner-Install-Guide.pdf)

- **One-click install** — a single installer (`.exe` on Windows, `.app` on macOS).
  **No Python, no terminal, no browser, no localhost** — it opens in its own app window.
- **Checks for updates itself** — when a new version is out, the app shows an
  **Update** button; one click downloads and runs the new installer.
- **Every currency pair** — all 113 FX pairs Yahoo serves weekly data for (majors +
  crosses + exotics, incl. the Chinese yuan / CNY), currencies only.
- **Clean dark UI** — a left sidebar for Majors / Crosses / Exotics / All / Watchlist,
  with your focus pairs starred first.
- **Search any pair** — type a currency or pair (e.g. `CNY`, `USD/JPY`) to see its
  current weekly situation — run length, direction and RSI — even when it isn't flagged.
- **Reversal score (0–100)** — ranks each streak by how ripe the reversal looks, from
  RSI, MACD, ATR stretch, streak length, structure and divergence.
- **Structure charts** — click any flagged pair for a 40-week candle chart with swing
  points and support/resistance, plus the full indicator readout and score breakdown.
- **100% free** — data from Yahoo Finance, no API key, no account.

---

## Install (one click)

Grab the file for your OS from the **[latest release](https://github.com/robinkelvin/fx-streak-scanner/releases/latest)**:

### Windows
1. Download **`FXStreakScanner-Setup-<ver>.exe`**.
2. Run it. It installs per-user (no admin) and adds Start-Menu/desktop shortcuts, with an
   optional **"start at login"** checkbox so it runs quietly on your always-on laptop.
3. Launch **FX Streak Scanner** — the app window opens and loads the scan.

> Windows SmartScreen may warn about an unknown publisher (the app isn't code-signed).
> Click **More info → Run anyway**.

### macOS
1. Download **`FXStreakScanner-macos-<ver>.zip`**, unzip it, drag **FX Streak Scanner.app**
   to **Applications**.
2. Double-click it; macOS says it "could not verify… is free of malware" — click **Done**.
3. Open **System Settings → Privacy & Security**, scroll to the bottom, click **Open Anyway**
   next to "FX Streak Scanner.app was blocked", and confirm. One-time step (the app isn't
   signed with a paid Apple certificate); after it, open it normally.

> On older macOS the right-click → **Open** → **Open** shortcut also works; on macOS Sequoia
> (15) and later you need the **Open Anyway** button in Privacy & Security.

Your settings and scan history live in a per-user folder
(`%LOCALAPPDATA%\FXStreakScanner` on Windows, `~/Library/Application Support/FXStreakScanner`
on macOS), so **updates and reinstalls never touch your config**.

### In-app updates
The app checks GitHub for a newer release on launch. When one exists, the sidebar shows
**⤓ Update to vX** — click it and the app downloads and runs the new installer (on macOS it
opens the download page). Turn it off with `"auto_update": false` in your `config.json`.

---

## The strategy it automates

1. On the **weekly** chart, scan **every currency pair** (113 pairs — all majors,
   minors and exotic crosses that have data; currencies only, no metals/crypto/stocks).
2. Flag any pair whose last **≥ 3 consecutive closed** weekly candles are all the same
   colour (all bullish = close > open, or all bearish = close < open). A near-flat week
   (a **doji** — body smaller than `doji_body_pct` of its range) is too indecisive to
   count, so it **breaks** the streak instead of being guessed as bull or bear.
3. You pull up those pairs next Monday and mark your own Fibonacci for the reversal.

> **The in-progress (current) week is excluded** — only *finished* weeks count toward
> the streak. A weekly candle is treated as closed only once a full 7 days have passed
> since it opened, so the forming week can never sneak into the count. The forming week
> is drawn as a grey candle on the right of each mini-chart, for context only.

## The reversal score (0–100)

After a streak is found, the app rates how ripe the reversal looks. Higher = riper.
It's transparent — the modal shows exactly how each point was earned:

| Factor | Max | What it rewards |
|--------|----:|-----------------|
| Momentum exhaustion (RSI 14w) | 25 | Streak pushing into overbought (bull) / oversold (bear) |
| Overextension (ATR) | 20 | Price stretched far from the 20-week EMA |
| Fading thrust (MACD) | 15 | Weekly MACD histogram shrinking — momentum rolling over |
| Streak length | 15 | Longer run = more extended |
| At structure level | 15 | Price sitting on prior support (bear) / resistance (bull) |
| Momentum divergence | 10 | Price makes a new extreme, RSI doesn't |

Bands: **prime** 80+, **strong** 60–79, **moderate** 40–59, **weak** <40. Flagged pairs
are sorted by score so the best setups are at the top. The score is a *shortlist ranker*,
not a trade signal — you still read the chart and place your own Fibonacci.

## Using the app

- **Sidebar** filters flagged pairs by group — **Majors** (the 7 USD pairs), **Crosses**
  (major-vs-major without USD, e.g. EUR/JPY), **Exotics** (anything with an EM currency —
  where the yuan pairs land), or **All**. It opens on **Majors**. Your `focus` pairs are
  starred ★ and sorted first.
- **Watchlist** shows pairs one weekly close away from a streak.
- **Search** (top-right) finds any pair's current situation, streak or not.
- **Rescan** (sidebar) forces a fresh pull; otherwise it auto-rescans every few hours.

> **Chinese yuan:** we use the **onshore CNY** (USD/CNY, EUR/CNY, CNY/JPY, …). The offshore
> **CNH** has no free weekly data on Yahoo, but onshore CNY tracks it within ~0.3%.

---

## Configure — `config.json`

Everything you'd want to tune lives in your per-user `config.json` (no code edits):

| Key | Meaning |
|-----|---------|
| `pairs` | Which pairs to scan (Yahoo symbol + display name). Add/remove freely. |
| `min_streak` | How many consecutive weeks triggers a flag. Default **3**. |
| `doji_body_pct` | A week whose body is smaller than this fraction of its range is a doji and breaks the streak. Default **0.1** (10%); set **0** to disable. |
| `focus` | Your closest-watched pairs — starred ★ and sorted first. |
| `default_filter` | Group shown on load: `major` / `cross` / `exotic` / `all`. Default **major**. |
| `rescan_hours` | How often it re-scans automatically. Default **6**. |
| `port` | Local port the app's in-process server binds (127.0.0.1 only). Default **8777**. |
| `auto_update` | Check GitHub for a newer version on launch. Default **true**; set **false** to pin. |
| `update_repo` | Which GitHub repo to update from. Default **robinkelvin/fx-streak-scanner**. |

Restart the app after editing.

---

## Run from source (developers)

The scan engine is pure Python 3 standard library — no dependencies — so you can run the
dashboard without building anything:

```bash
python3 app/server.py      # -> http://localhost:8777 in your browser
python3 app/scanner.py     # one-shot report in the terminal, no server
```

The **native window** needs `pywebview` (`pip install pywebview`):

```bash
pip install pywebview
python3 app/desktop.py      # opens the app window
```

### Build the installers

PyInstaller freezes the app; the spec is cross-platform. Build on the matching OS:

```bash
pip install pyinstaller pywebview          # + pythonnet on Windows
pyinstaller --noconfirm packaging/FXStreakScanner.spec
#   Windows -> dist/FXStreakScanner/FXStreakScanner.exe   (wrap with windows/installer.iss via Inno Setup 6)
#   macOS   -> dist/FX Streak Scanner.app
```

### Releases (CI)

Push a version tag and GitHub Actions (`.github/workflows/release.yml`) builds the
Windows installer `.exe` and the macOS `.app` zip on free runners and attaches them to a
Release — no Windows box or Inno Setup needed on your end:

```bash
echo -n 2.0.1 > app/version.txt     # bump first
git tag v2.0.1 && git push origin v2.0.1
```

---

## How it works (files)

Shipped code and your data are kept apart, so an update replaces the whole app without
touching your settings.

```
fx-streak-scanner/
├─ app/                 ← CODE (bundled into the app / replaced on update)
│  ├─ desktop.py        Native-window entry (pywebview) — the packaged app runs this.
│  ├─ scanner.py        Fetches weekly candles, excludes the forming week, detects streaks. Runnable alone.
│  ├─ indicators.py     RSI, MACD, ATR, EMA, swing points, support/resistance, divergence, score.
│  ├─ server.py         Tiny stdlib server (127.0.0.1) + background auto-rescan; serves the dashboard.
│  ├─ dashboard.html    The dark sidebar UI (filters, watchlist, search, candlestick charts).
│  ├─ selfupdate.py     Checks GitHub and launches the new installer (in-app update).
│  ├─ paths.py          Resolves code vs. data (dev folder, or per-user app-data when frozen).
│  ├─ config.default.json  Shipped defaults — copied to your config on first run only.
│  └─ version.txt       App version (bump before each release).
├─ packaging/           ← PyInstaller spec (freezes the native app).
├─ windows/installer.iss← Inno Setup script (wraps the Windows build into the installer).
├─ macos/               ← legacy .command launchers (run-from-source helpers).
├─ .github/workflows/   ← CI that builds both installers on a version tag.
└─ data/                ← dev-mode data dir (config.json + results.json); frozen app uses a per-user folder.
```

On a fresh install, `config.json` is seeded from `app/config.default.json` the first time
it runs — so a new install works out of the box and an existing one keeps your settings.

Not financial advice — a scanner to save you flipping through charts.

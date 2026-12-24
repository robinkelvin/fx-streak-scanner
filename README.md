# FX Weekly Streak Scanner 📈

Finds currency pairs that have a **streak of N+ consecutive same-direction closed
weekly candles** (your reversal setup) — so you know which pairs to pull up and mark
your own Fibonacci on for the following Monday.

> 📄 **Install guide (PDF):** [docs/FX-Streak-Scanner-Install-Guide.pdf](docs/FX-Streak-Scanner-Install-Guide.pdf) — step-by-step for Windows & macOS. &nbsp; ⬇️ **Downloads:** [latest release](https://github.com/robinkelvin/fx-streak-scanner/releases/latest)

- **Every currency pair** — all 113 FX pairs Yahoo serves weekly data for (majors + exotics,
  incl. the Chinese yuan / CNY), currencies only.
- **Filter by group** — Majors / Crosses / Exotics, with your focus pairs starred first.
- **Search any pair** — type a currency or pair (e.g. `CNY`, `USD/JPY`) to see its current
  weekly situation — run length, direction and RSI — even when it isn't in a 3-week streak.
- **Reversal score (0–100)** — ranks each streak by how ripe the reversal looks, from
  RSI, MACD, ATR stretch, streak length, structure and divergence.
- **Structure charts** — click any pair for a 40-week candle chart with swing points and
  support/resistance, plus the full indicator readout and score breakdown.
- **100% free** — data from Yahoo Finance, no API key, no account.
- **Zero dependencies** — pure Python 3 standard library. Nothing to `pip install`.
- **Runs forever** on your laptop as a tiny local web server, auto-rescanning on a schedule.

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
> since it opened, so the forming week can never sneak into the count (this was a real
> bug in the first build — Yahoo returns the forming week as an extra bar). The forming
> week is drawn as a grey candle on the right of each mini-chart, for context only.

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

## Filtering

The top bar filters flagged pairs by group — **Majors** (the 7 USD pairs), **Crosses**
(major-vs-major without USD, e.g. EUR/JPY, GBP/JPY), **Exotics** (anything with an EM
currency — this is where the yuan pairs land), or **All**. It opens on **Majors**. Your
`focus` pairs (edit in `config.json`) are starred ★ and sorted first in every view.

> **Chinese yuan:** we use the **onshore CNY** (USD/CNY, EUR/CNY, CNY/JPY, …). The offshore
> **CNH** has no free weekly data on Yahoo, but onshore CNY tracks it within ~0.3%.

---

## Run it

```bash
cd ~/4d/fx-streak-scanner
python3 app/server.py
```

Then open **http://localhost:8777**. Click **Rescan now** anytime, or let it
auto-rescan every few hours.

A one-shot report in the terminal (no server):

```bash
python3 app/scanner.py
```

---

## macOS — install, run, update

The `macos/` folder has double-clickable launchers (no Terminal knowledge needed).
Uses the Mac's own `python3` (install once with `xcode-select --install` or
`brew install python` if you don't have it). Your settings live in `data/` (portable)
or `~/Library/Application Support/FXStreakScanner` (auto-start), so updates never
touch them.

| Double-click | What it does |
|---|---|
| `macos/run.command` | Start the scanner and open the dashboard. |
| `macos/make-app.command` | Build a real **`FX Streak Scanner.app`** (into `dist/`) that runs hidden — drag it to `/Applications`. |
| `macos/install-autostart.command` | Keep it running forever: starts at login, restarts on crash/reboot (launchd). |
| `macos/uninstall-autostart.command` | Stop & remove the auto-start agent (keeps your data). |
| `macos/update.command` | Update in place — `git pull` if it's a clone, else downloads the latest. Keeps your settings. |

> First time you double-click a `.command`, macOS Gatekeeper may ask — right-click →
> **Open** once to approve it.

**On a Linux server laptop:** code is identical (pure stdlib) —
`nohup python3 app/server.py &` + cron, or a systemd unit.

---

## Source & releases (GitHub)

The repo is the backup and the build factory. Push a version tag and GitHub
Actions (`.github/workflows/release.yml`) builds **everything on free runners** and
attaches it to a Release — so you never need Inno Setup or a Windows box to get the
installer `.exe`:

```bash
# bump app/version.txt first, then:
git tag v1.0.1
git push origin v1.0.1
```

Produces, on the Release page: the Windows **installer `.exe`**, the Windows
**portable zip**, the **macOS zip**, and **`fx-streak-scanner-app.zip`** (the code-only
zip the self-updater downloads). On any machine that's a `git clone`, updating is just
`git pull` (or the update script).

### Automatic updates on launch

Every launcher runs `app/selfupdate.py` **before** starting the server: it asks GitHub
for the latest release, and if it's newer than `app/version.txt` it downloads the code,
**byte-compiles it (rolls back to `app.bak` if that fails)**, swaps it in, then starts.
So your always-on laptop quietly self-updates each time it (re)starts — no scripts to run.

- Best-effort: offline or GitHub down? It times out in a few seconds and runs the
  current version — startup is never blocked.
- Your `data/` (config + results) is never touched.
- Turn it off with `"auto_update": false` in `config.json`. Point it at a different
  repo with `"update_repo": "owner/name"`.
- The dashboard header shows **`v1.1.0 (latest)`** or **`vX ready — installs on restart`**.

---

## Windows — install, run, update

The `windows/` folder makes this a proper Windows app. **No Python install needed** —
a small self-contained Python (~12 MB) is fetched into `runtime\` on first run (or
bundled into the installer at build time). Your settings live in
`%LOCALAPPDATA%\FXStreakScanner` (installed build) or in `data\` next to `app\`
(portable build), so **updates never overwrite your config**.

**Two ways to ship it:**

- **Portable** — unzip `FXStreakScanner-portable-<ver>.zip` anywhere and double-click
  `windows\run.bat`. First launch sets up Python, then the dashboard opens at
  `http://localhost:8777`. Nothing is installed; delete the folder to remove it.
- **Installer** — run `FXStreakScanner-Setup-<ver>.exe`. Per-user (no admin),
  adds Start-Menu/desktop shortcuts, and an optional **"start at login (hidden)"**
  checkbox so the scanner runs forever in the background on your spare laptop.

**Updating** (keeps all your settings):

- Run `windows\update.bat` — it downloads the latest code and swaps only `app\`
  (once the GitHub repo is live; set `RELEASE_URL` in that file). Offline? Drag a
  downloaded `fx-streak-scanner-app.zip` onto `update.bat`.
- Or with the installer: just run the newer `...-Setup.exe` over the top.
- The previous code is kept in `app.bak` until you're happy.

**Building the packages on the laptop** (you only do this to *produce* the files):

```bat
windows\make-portable.bat      :: -> dist\FXStreakScanner-portable-<ver>.zip
windows\build.bat              :: -> dist\FXStreakScanner-Setup-<ver>.exe  (needs Inno Setup 6, free)
```

Bump `app\version.txt` before building a release so the updater can tell versions apart.

---

## Configure — `data/config.json`

Everything you'd want to tune lives here (no code edits):

| Key | Meaning |
|-----|---------|
| `pairs` | Which pairs to scan (Yahoo symbol + display name). Add/remove freely. |
| `min_streak` | How many consecutive weeks triggers a flag. Default **3**. |
| `doji_body_pct` | A week whose body is smaller than this fraction of its range is a doji and breaks the streak. Default **0.1** (10%); set **0** to disable. |
| `focus` | Your closest-watched pairs — starred ★ and sorted first. |
| `default_filter` | Group shown on load: `major` / `cross` / `exotic` / `all`. Default **major**. |
| `rescan_hours` | How often the server re-scans automatically. Default **6**. |
| `port` | Web server port. Default **8777**. |
| `auto_update` | Check GitHub for a newer version on launch and apply it. Default **true**; set **false** to pin the version. |
| `update_repo` | Which GitHub repo to update from. Default **robinkelvin/fx-streak-scanner**. |

Restart the server after editing.

---

## How it works (files)

Code and data are kept apart so updates can safely replace the whole `app/` folder
without ever touching your settings.

```
fx-streak-scanner/
├─ app/                 ← CODE (this is what an update replaces)
│  ├─ scanner.py        Fetches weekly candles, excludes the forming week, detects streaks. Runnable alone.
│  ├─ indicators.py     RSI, MACD, ATR, EMA, swing points, support/resistance, divergence, score.
│  ├─ server.py         Tiny stdlib web server + background auto-rescan.
│  ├─ dashboard.html    The dark trader dashboard (filters + candlestick signal).
│  ├─ paths.py          Resolves where code vs. data live (portable or installed).
│  ├─ config.default.json  Shipped defaults — copied into data/ on first run only.
│  └─ version.txt       App version (bump before each release).
├─ data/                ← YOUR DATA (never touched by an update)
│  ├─ config.json       All your settings.
│  └─ results.json      Latest scan output (auto-written).
├─ windows/             ← Windows packaging: run / update / setup / installer scripts.
├─ macos/               ← macOS packaging: run / update / autostart / .app builder.
├─ .github/workflows/   ← CI that auto-builds every installer on a version tag.
├─ dist/                ← Built .zip / .exe / .app land here (git-ignored).
└─ run.sh               ← dev launcher (python3 app/server.py).
```

On a fresh machine, `data/config.json` is seeded from `app/config.default.json` the
first time it runs — so a new install works out of the box, and an existing install
keeps whatever you've customised.

Not financial advice — a scanner to save you flipping through charts.

# Meridian

A static website covering every stock on the Thai **SET** and **mai** and every security on **NASDAQ**. It has a screener, a sector tree, a heatmap, and a page per stock with daily and 10-minute candle charts (SMA 10/20/50/200), fundamentals, SEC filings and news.

Everything runs for free: a Python pipeline on a scheduled GitHub Actions job writes compressed JSON, and a Svelte site on GitHub Pages reads it. There is no backend server.

## Layout

```
pipeline/            Python daily job
  run.py             entry point: universe -> prices -> details -> build
  universe.py        ticker lists (NASDAQ Trader + SET listed-company files), delisting tracking
  prices.py          daily bars (incremental) and 5m -> 10m intraday bars, SMAs
  details.py         Yahoo profile/fundamentals/news (weekly rotation), SEC EDGAR filings + TTM financials
  build.py           writes the site's data files
  common.py          paths, retry/backoff, failure log, gzip writer
web/                 Svelte 5 + Vite static site
  src/views/         Screener, Stock, Chart, Tree (sectors), Heatmap, Search
.github/workflows/daily.yml   schedule, state cache, build, deploy
```

**Frontend framework:** Svelte 5 + Vite, because it compiles to a small bundle with no runtime virtual DOM, which keeps a 4,000-row virtualized table fast on phones.

## How the daily job works

The job runs at **22:30 UTC, Monday to Friday** (05:30 Bangkok, after the US close), and can also be started by hand from the Actions tab.

1. **Restore state.** Parquet price history, the details cache and the universe are kept as assets on a GitHub Release named `state` (not in git, so the repo stays small). The first run has no state and backfills everything.
2. **Universe.** Downloads `nasdaqlisted.txt` and the SET listed-company files (English and Thai). Test issues are dropped, and warrants, units, rights, preferreds and notes are filtered out by name. ETFs are kept but tagged. A ticker that disappears is marked `delisted` with a date, and its history is kept. If a source fails, yesterday's list for that exchange is reused, so a bad download can't delist a whole exchange.
3. **Daily prices.** Batched `yf.download` calls of 100 tickers fetch the last 10 days and merge them into the stored history. If the overlapping closes differ by more than 0.2%, which means a split or dividend adjustment, that ticker's full history is refetched. New tickers get full history (`period="max"`).
4. **Intraday.** 5-minute bars are fetched (60 days for new tickers, 5 days otherwise), aggregated to 10-minute bars in exchange-local time, and kept for 40 days. The site shows the last ~30 sessions.
5. **Details.** Yahoo `.info` and news are refreshed on a 7-day rotation of up to 1,500 tickers a day. Market cap and P/E are rescaled to the latest close every day. For NASDAQ, SEC EDGAR filings lists are refreshed only for companies that filed since the last run (from the EDGAR daily master index), and `companyfacts` (TTM revenue, net income, margins, EPS, shares) is refetched only when a new 10-K/10-Q appears.
6. **Build.** Computes SMAs and writes the files below. Bars for a session that is still open are dropped, which only matters for manual runs.
7. **Deploy.** Saves state, builds the site, and publishes `web/dist` to GitHub Pages.

A failed ticker is logged and skipped, and the run continues. Failures are listed in `data/failed.json.gz`, and the count is in `data/meta.json`.

### Output files (`web/public/data/`)

| File | Contents |
| --- | --- |
| `meta.json` | generation time, last bar date per exchange ("data as of"), USD/THB rate, counts |
| `index.json.gz` | one columnar row per ticker for the screener, sector tree, heatmap and search |
| `t/{EX}_{SYM}.json.gz` | full daily OHLCV + SMAs, fundamentals with source, filings, news |
| `i/{EX}_{SYM}.json.gz` | 10-minute OHLCV + SMAs |

The files are gzipped. GitHub Pages serves them as plain bytes, and the browser decompresses them with `DecompressionStream`.

## Data sources and their limits

| Source | Used for | Limits / caveats |
| --- | --- | --- |
| [NASDAQ Trader `nasdaqlisted.txt`](https://www.nasdaqtrader.com/dynamic/SymDir/nasdaqlisted.txt) | NASDAQ universe | Updated nightly. "Common stock" is inferred from the security name. |
| [SET listed-company file](https://www.set.or.th/dat/eod/listedcompany/static/listedCompanies_en_US.xls) (+ `_th_TH`) | SET + mai universe, Thai names, SET industry/sector | Served as an HTML table. `robots.txt` disallows `/dat/`, and SET's terms limit data to personal non-commercial use without permission. We download one small file a day; review the terms before any commercial use. |
| Yahoo Finance via [yfinance](https://github.com/ranaroussi/yfinance) | prices, intraday, profiles, fundamentals, news, USD/THB | Unofficial and rate-limited. Intraday data only covers the last 60 days, and there is no 10m interval (we aggregate 5m). Fields are sometimes missing; missing values show "not available" and are never estimated. News may mention a stock only in passing. |
| [SEC EDGAR](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) | NASDAQ filings, TTM financials | 10 requests/s max (we use 8), and a `User-Agent` with contact info is required. Foreign filers (20-F, IFRS) fall back to Yahoo. |
| SET website | announcements | Linked out to each company's news page instead of copying them, because of SET's terms. |
| [TradingView Lightweight Charts](https://github.com/tradingview/lightweight-charts) | charts | Apache-2.0. The attribution logo is kept, as its NOTICE requires. |

### Free-tier budget

GitHub Pages allows a 1 GB site and 100 GB/month of bandwidth. The full universe is about 5,660 tickers (3,430 NASDAQ stocks, 1,302 NASDAQ ETFs, 700 SET, 229 mai) and an estimated **~350–400 MB** of data, measured from a 41-ticker sample at about 53 KB of daily data plus 8.5 KB of intraday data per ticker. A daily run should take about 30–45 minutes, and the first backfill longer. GitHub Actions is unlimited for public repos, with a 6-hour cap per job. The workflow prints `du -sh web/dist` on every run. If it gets near 1 GB, the options are trimming daily history for the screener-only tickers or moving to Cloudflare Pages (20,000-file limit).

## Setup

1. Push this repo to GitHub as a **public** repo, because Pages on private repos needs a paid plan.
2. In **Settings → Pages**, set *Source* to **GitHub Actions**.
3. In **Settings → Secrets and variables → Actions → Variables**, add `SEC_USER_AGENT`, for example `Meridian yourname@example.com`. EDGAR requires contact info. Without it, SEC data is skipped and NASDAQ financials come from Yahoo.
4. Under **Actions → Daily data + deploy → Run workflow**, enter `20` to test 20 tickers per exchange, then run it again with `0` for the full universe.

## Run locally

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r pipeline/requirements.txt

cd pipeline
MERIDIAN_SAMPLE=20 SEC_USER_AGENT="Meridian you@example.com" python run.py   # 20 per exchange; omit MERIDIAN_SAMPLE for all
cd ../web
npm install
npm run dev        # http://localhost:5173
npm run build      # static site in web/dist
```

State goes to `state/` and output goes to `web/public/data/`. Override them with `MERIDIAN_STATE` and `MERIDIAN_OUT`. Each pipeline module has a small self-check (`python prices.py`, `python details.py`, `python build.py`).

Prices are in each stock's own currency (USD or THB). The combined screener can convert THB values to USD with the day's rate. End-of-day data only; this is not investment advice.

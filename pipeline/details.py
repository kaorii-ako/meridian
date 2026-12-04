"""Fundamentals + news (yfinance, weekly rotation) and SEC filings + reported financials (EDGAR)."""
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone

import requests
import yfinance as yf

from common import STATE, fail, load_json, retry, save_json

DETAILS = STATE / "details.json"
INFO_FIELDS = [
    "marketCap", "trailingPE", "forwardPE", "trailingEps", "dividendYield", "totalRevenue", "netIncomeToCommon",
    "grossMargins", "operatingMargins", "profitMargins", "debtToEquity", "sharesOutstanding", "sector", "industry",
    "longBusinessSummary", "currency", "financialCurrency", "website", "regularMarketPrice", "longName",
]
ROTATION_DAYS = 7
INFO_CAP = int(os.environ.get("MERIDIAN_INFO_CAP", 1500))
SEC_UA = os.environ.get("SEC_USER_AGENT", "")
FILING_FORMS = {"10-K", "10-Q", "8-K", "20-F", "40-F", "6-K", "10-K/A", "10-Q/A"}
REPORT_FORMS = {"10-K", "10-Q", "10-K/A", "10-Q/A"}


def utcnow():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def news_item(n):
    c = n.get("content", n)
    url = (c.get("canonicalUrl") or {}).get("url") or (c.get("clickThroughUrl") or {}).get("url")
    if not c.get("title") or not url:
        return None
    return {"title": c["title"], "url": url, "src": (c.get("provider") or {}).get("displayName"), "date": c.get("pubDate")}


def fetch_yf(sym):
    t = yf.Ticker(sym)
    info = retry(lambda: t.info, tries=3, base=20, what=f"info {sym}")
    news = []
    try:
        news = [x for x in map(news_item, t.news or []) if x][:10]
    except Exception as e:
        print(f"[warn] news {sym}: {e}")
    return {k: info.get(k) for k in INFO_FIELDS}, news


def update_yf(uni, keys, det):
    stale_before = (datetime.now(timezone.utc) - timedelta(days=ROTATION_DAYS)).isoformat()
    due = sorted((k for k in keys if det.get(k, {}).get("info_at", "") < stale_before), key=lambda k: det.get(k, {}).get("info_at", ""))
    never = sum("info_at" not in det.get(k, {}) for k in keys)
    todo = due[: min(INFO_CAP, max(-(-len(keys) // ROTATION_DAYS), never))]
    print(f"yfinance info+news: {len(todo)} of {len(due)} due")

    def one(k):
        try:
            info, news = fetch_yf(uni[k]["yf"])
            d = det.setdefault(k, {})
            d.update(info=info, news=news, info_at=utcnow())
        except Exception as e:
            fail(k, "info", e)
        time.sleep(0.5)

    with ThreadPoolExecutor(4) as ex:
        list(ex.map(one, todo))


class Sec:
    def __init__(self):
        self.s = requests.Session()
        self.s.headers.update({"User-Agent": SEC_UA, "Accept-Encoding": "gzip, deflate"})
        self.lock = threading.Lock()
        self.last = 0.0

    def get(self, url):
        def go():
            with self.lock:
                wait = self.last + 0.125 - time.monotonic()  # SEC allows 10 req/s; stay at 8
                if wait > 0:
                    time.sleep(wait)
                self.last = time.monotonic()
            r = self.s.get(url, timeout=60)
            if r.status_code == 404:
                return None
            r.raise_for_status()
            return r

        return retry(go, tries=4, base=10, what=url)


def ttm(facts, concepts, unit):
    best = None
    for c in concepts:
        rows = ((facts.get("us-gaap") or {}).get(c) or {}).get("units", {}).get(unit) or []
        rows = [r for r in rows if "start" in r and r.get("form") in REPORT_FORMS]
        if not rows:
            continue
        spans = {}
        for r in sorted(rows, key=lambda r: r["filed"]):
            s, e = date.fromisoformat(r["start"]), date.fromisoformat(r["end"])
            spans[(s, e)] = r["val"]
        end = max(e for _, e in spans)
        start = min(s for s, e in spans if e == end)
        days = (end - start).days
        val = None
        if 350 <= days <= 380:
            val = spans[(start, end)]
        else:
            prev = [(s, e) for s, e in spans if abs((e - s).days - days) <= 7 and 358 <= (end - e).days <= 372]
            fy = [(s, e) for s, e in spans if 350 <= (e - s).days <= 380 and prev and prev[0][1] < e < end]
            if prev and fy:
                val = spans[max(fy, key=lambda p: p[1])] + spans[(start, end)] - spans[prev[0]]
        if val is not None and (best is None or end > best[1]):
            best = (val, end)
    return best


def from_facts(facts):
    rev = ttm(facts, ["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "SalesRevenueNet", "RevenueFromContractWithCustomerIncludingAssessedTax"], "USD")
    ni = ttm(facts, ["NetIncomeLoss"], "USD")
    gp = ttm(facts, ["GrossProfit"], "USD")
    op = ttm(facts, ["OperatingIncomeLoss"], "USD")
    eps = ttm(facts, ["EarningsPerShareDiluted", "EarningsPerShareBasic"], "USD/shares")
    out = {}
    if rev:
        out["rev"], out["period_end"] = rev[0], rev[1].isoformat()
        for name, x in (("gm", gp), ("om", op), ("nm", ni)):
            if x and x[1] == rev[1] and rev[0]:
                out[name] = x[0] / rev[0]
    if ni:
        out["ni"] = ni[0]
    if eps:
        out["eps"] = eps[0]
    sh = ((facts.get("dei") or {}).get("EntityCommonStockSharesOutstanding") or {}).get("units", {}).get("shares") or []
    if sh:
        last = max(sh, key=lambda r: (r["end"], r["filed"]))
        out["shares"] = sum(r["val"] for r in sh if r["end"] == last["end"] and r["accn"] == last["accn"])
    return out


def master_index_ciks(sec, since, until):
    ciks, d = set(), since
    while d <= until:
        q = (d.month - 1) // 3 + 1
        r = sec.get(f"https://www.sec.gov/Archives/edgar/daily-index/{d.year}/QTR{q}/master.{d:%Y%m%d}.idx")
        if r is not None:
            for line in r.text.splitlines():
                p = line.split("|")
                if len(p) == 5 and p[0].isdigit() and p[2] in FILING_FORMS:
                    ciks.add(int(p[0]))
        d += timedelta(days=1)
    return ciks


def update_sec(uni, keys, det):
    if not SEC_UA:
        print("[warn] SEC_USER_AGENT not set; skipping EDGAR (NASDAQ financials fall back to yfinance)")
        return
    sec = Sec()
    j = sec.get("https://www.sec.gov/files/company_tickers_exchange.json").json()
    tick = {row[j["fields"].index("ticker")]: row[j["fields"].index("cik")] for row in j["data"]}
    meta = load_json(STATE / "sec_meta.json", {})
    today = date.today()
    since = date.fromisoformat(meta["index_through"]) + timedelta(days=1) if "index_through" in meta else today
    changed = master_index_ciks(sec, since, today - timedelta(days=1)) if since < today else set()

    nasdaq = [k for k in keys if uni[k]["ex"] == "NASDAQ" and not uni[k]["etf"]]
    todo = []
    for k in nasdaq:
        cik = tick.get(k.split(":", 1)[1].replace(".", "-")) or tick.get(k.split(":", 1)[1])
        d = det.setdefault(k, {})
        if not cik:
            d.pop("cik", None)
            continue
        if d.get("cik") != cik or "filings" not in d or "sec_src" not in d or cik in changed:
            d["cik"] = cik
            todo.append(k)
    print(f"SEC: {len(changed)} filers since {since}, {len(todo)} submissions to fetch")

    def one(k):
        d = det[k]
        try:
            sub = sec.get(f"https://data.sec.gov/submissions/CIK{d['cik']:010d}.json").json()
            rec = sub["filings"]["recent"]
            filings = [
                {"form": f, "date": fd, "desc": pd_ or f,
                 "url": f"https://www.sec.gov/Archives/edgar/data/{d['cik']}/{acc.replace('-', '')}/{doc}"}
                for f, fd, acc, doc, pd_ in zip(rec["form"], rec["filingDate"], rec["accessionNumber"], rec["primaryDocument"], rec["primaryDocDescription"])
                if f in FILING_FORMS
            ][:25]
            d["filings"] = filings
            latest_report = next((f["url"] for f in filings if f["form"] in REPORT_FORMS), None)
            if latest_report and latest_report != d.get("sec_src"):
                facts = sec.get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{d['cik']:010d}.json")
                d["sec"] = from_facts(facts.json().get("facts", {})) if facts is not None else {}
            d["sec_src"] = latest_report
        except Exception as e:
            fail(k, "sec", e)

    with ThreadPoolExecutor(4) as ex:
        list(ex.map(one, todo))
    meta["index_through"] = (today - timedelta(days=1)).isoformat()
    save_json(STATE / "sec_meta.json", meta)


def update(uni, keys):
    det = load_json(DETAILS, {})
    update_yf(uni, keys, det)
    save_json(DETAILS, det)
    update_sec(uni, keys, det)
    save_json(DETAILS, det)
    return det


if __name__ == "__main__":
    f = {"us-gaap": {"Revenues": {"units": {"USD": [
        {"start": "2024-01-01", "end": "2024-12-31", "val": 100, "form": "10-K", "filed": "2025-02-01"},
        {"start": "2024-01-01", "end": "2024-06-30", "val": 40, "form": "10-Q", "filed": "2024-08-01"},
        {"start": "2025-01-01", "end": "2025-06-30", "val": 60, "form": "10-Q", "filed": "2025-08-01"},
    ]}}}}
    assert ttm(f, ["Revenues"], "USD") == (120, date(2025, 6, 30)), ttm(f, ["Revenues"], "USD")
    print("details self-check ok")

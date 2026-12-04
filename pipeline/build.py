"""Turn pipeline state into the static files the site reads: meta.json, index.json.gz, t/*.json.gz, i/*.json.gz."""
import json
from datetime import datetime, timezone

import pandas as pd

from common import FAILED, OUT, fid, rnd, write_gz
from prices import SMAS, TZ, with_smas

CURRENCY = {"NASDAQ": "USD", "SET": "THB", "mai": "THB"}
INTRA_SHOW_DAYS = 30
CLOSE = {"NASDAQ": "16:30", "SET": "17:00", "mai": "17:00"}

SET_SECTOR = {
    "Agribusiness": "Consumer Defensive", "Food & Beverage": "Consumer Defensive",
    "Fashion": "Consumer Cyclical", "Home & Office Products": "Consumer Cyclical",
    "Personal Products & Pharmaceuticals": "Consumer Defensive",
    "Banking": "Financial Services", "Finance & Securities": "Financial Services", "Insurance": "Financial Services",
    "Automotive": "Consumer Cyclical", "Industrial Materials & Machinery": "Industrials", "Packaging": "Consumer Cyclical",
    "Paper & Printing Materials": "Basic Materials", "Petrochemicals & Chemicals": "Basic Materials",
    "Steel and Metal Products": "Basic Materials", "Construction Materials": "Basic Materials",
    "Construction Services": "Industrials", "Property Development": "Real Estate", "Property Fund & REITs": "Real Estate",
    "Energy & Utilities": "Energy", "Commerce": "Consumer Cyclical", "Health Care Services": "Healthcare",
    "Media & Publishing": "Communication Services", "Professional Services": "Industrials",
    "Tourism & Leisure": "Consumer Cyclical", "Transportation & Logistics": "Industrials",
    "Electronic Components": "Technology", "Information & Communication Technology": "Technology",
}
SET_INDUSTRY = {
    "Agro & Food Industry": "Consumer Defensive", "Consumer Products": "Consumer Cyclical", "Financials": "Financial Services",
    "Industrials": "Industrials", "Industrial": "Industrials", "Property & Construction": "Real Estate",
    "Resources": "Energy", "Services": "Industrials", "Technology": "Technology",
}

INDEX_COLS = [
    "k", "s", "n", "nt", "x", "e", "dl", "cur", "sec", "ind", "si", "ss",
    "p", "ch", "cp", "v", "v20", "h52", "l52", "mc", "pe", "fpe", "eps", "dy", "rev", "ni", "fc",
    "gm", "om", "nm", "de", "sh", "s10", "s20", "s50", "s200", "dt",
]


def completed(df, ex, now=None):
    """Drop today's bar while the exchange session is still open (manual runs during trading hours)."""
    now = (now or pd.Timestamp.now(TZ[ex])).tz_localize(None)
    if now.strftime("%H:%M") < CLOSE[ex]:
        return df[df.index < now.normalize()]
    return df


def taxonomy(u, info):
    sec = info.get("sector") or SET_SECTOR.get(u.get("set_sec")) or SET_INDUSTRY.get(u.get("set_ind"))
    if u["etf"]:
        sec = sec or "ETF"
    ind = info.get("industry") or u.get("set_sec") or u.get("set_ind")
    return sec or "Unclassified", ind or "Unclassified"


def scaled(v, close, ref):
    return v * close / ref if v is not None and close and ref else None


def fundamentals(u, d, close):
    info = (d or {}).get("info") or {}
    sec = (d or {}).get("sec") or {}
    ref = info.get("regularMarketPrice")
    eps_src = "SEC" if "eps" in sec else "Yahoo"
    eps = sec.get("eps", info.get("trailingEps"))
    if "eps" in sec:
        pe = close / sec["eps"] if sec["eps"] and sec["eps"] > 0 else None
    else:
        pe = scaled(info.get("trailingPE"), close, ref)
    de = info.get("debtToEquity")
    f = {
        "mc": scaled(info.get("marketCap"), close, ref),
        "pe": pe,
        "fpe": scaled(info.get("forwardPE"), close, ref),
        "eps": eps,
        "dy": info.get("dividendYield"),
        "rev": sec.get("rev", info.get("totalRevenue")),
        "ni": sec.get("ni", info.get("netIncomeToCommon")),
        "gm": sec.get("gm", info.get("grossMargins")),
        "om": sec.get("om", info.get("operatingMargins")),
        "nm": sec.get("nm", info.get("profitMargins")),
        "de": de / 100 if de is not None else None,
        "sh": sec.get("shares", info.get("sharesOutstanding")),
        "fc": "USD" if "rev" in sec else info.get("financialCurrency") or CURRENCY[u["ex"]],
    }
    src = {
        "fin": "SEC EDGAR" if "rev" in sec else "Yahoo Finance",
        "eps": eps_src,
        "period_end": sec.get("period_end"),
    }
    if f["rev"] and f["ni"] is not None:
        f["nm"] = f["ni"] / f["rev"]
    if not f["rev"]:
        f["gm"] = f["om"] = f["nm"] = None  # Yahoo reports 0% margins for companies with no revenue
    return f, src


def price_stats(df):
    last = df.iloc[-1]
    prev = df["close"].iloc[-2] if len(df) > 1 else None
    yr = df.iloc[-252:]
    s = {
        "p": last["close"],
        "ch": last["close"] - prev if prev else None,
        "cp": (last["close"] / prev - 1) * 100 if prev else None,
        "v": last["volume"],
        "v20": df["volume"].iloc[-20:].mean(),
        "h52": yr["high"].max(),
        "l52": yr["low"].min(),
        "dt": df.index[-1].strftime("%Y-%m-%d"),
    }
    for n in SMAS:
        s[f"s{n}"] = last[f"sma{n}"]
    return s


def series(df, t):
    out = {"t": t}
    for c, short in (("open", "o"), ("high", "h"), ("low", "l"), ("close", "c")):
        out[short] = [rnd(x) for x in df[c]]
    out["v"] = [int(x) if pd.notna(x) else 0 for x in df["volume"]]
    for n in SMAS:
        out[f"s{n}"] = [rnd(x) for x in df[f"sma{n}"]]
    return out


def epoch(idx):
    return pd.DatetimeIndex(idx).as_unit("s").asi8.tolist()


def build(uni, daily, intra, det, fx):
    rows, as_of = [], {}
    for k, u in uni.items():
        df = daily.get(k)
        if df is not None:
            df = completed(df, u["ex"])
        if df is None or df.empty:
            continue
        d = det.get(k, {})
        info = d.get("info") or {}
        dfs = with_smas(df)
        st = price_stats(dfs)
        f, src = fundamentals(u, d, st["p"])
        sec, ind = taxonomy(u, info)
        sym = k.split(":", 1)[1]
        rec = {
            "k": k, "s": sym, "n": info.get("longName") or u["name"], "nt": u.get("name_th"), "x": u["ex"],
            "e": int(u["etf"]), "dl": int(u.get("delisted", False)), "cur": CURRENCY[u["ex"]],
            "sec": sec, "ind": ind, "si": u.get("set_ind"), "ss": u.get("set_sec"), **st, **f,
        }
        rows.append([rnd(rec[c]) if isinstance(rec[c], float) else rec[c] for c in INDEX_COLS])
        if not u.get("delisted"):
            ex = "SET" if u["ex"] == "mai" else u["ex"]
            as_of[ex] = max(as_of.get(ex, ""), st["dt"])

        page = {
            "k": k, "row": dict(zip(INDEX_COLS, rows[-1])),
            "desc": info.get("longBusinessSummary"), "web": info.get("website"),
            "src": src, "info_at": d.get("info_at"),
            "news": d.get("news") or [], "filings": d.get("filings"),
            "cik": d.get("cik"), "yf": u["yf"], "first_seen": u.get("first_seen"), "delisted_on": u.get("delisted_on"),
            "d": series(dfs, epoch(dfs.index)),
        }
        write_gz(OUT / "t" / f"{fid(k)}.json.gz", page)

        x = intra.get(k)
        if x is not None and len(x):
            xs = with_smas(x)
            days = xs.index.normalize().unique()
            xs = xs[xs.index >= days[-INTRA_SHOW_DAYS:].min()]
            # Wall-clock exchange time encoded as UTC so the chart's axis shows local session times.
            write_gz(OUT / "i" / f"{fid(k)}.json.gz", series(xs, epoch(xs.index)))

    write_gz(OUT / "index.json.gz", {"cols": INDEX_COLS, "rows": rows})
    meta = {
        "generated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "as_of": as_of, "usdthb": fx, "count": len(rows),
        "failed": len(FAILED),
    }
    (OUT / "meta.json").write_text(json.dumps(meta))
    write_gz(OUT / "failed.json.gz", FAILED)
    return meta


if __name__ == "__main__":
    assert taxonomy({"etf": False, "set_sec": "Banking", "set_ind": "Financials"}, {}) == ("Financial Services", "Banking")
    assert taxonomy({"etf": False, "set_ind": "Industrial"}, {}) == ("Industrials", "Industrial")
    assert taxonomy({"etf": False}, {"sector": "Technology", "industry": "Semiconductors"}) == ("Technology", "Semiconductors")
    f, _ = fundamentals({"ex": "NASDAQ"}, {"info": {"trailingPE": 20, "regularMarketPrice": 10, "debtToEquity": 50}}, 12)
    assert f["pe"] == 24 and f["de"] == 0.5
    ix = pd.DatetimeIndex(["2026-01-02 10:00"]).as_unit("us")
    assert epoch(ix) == [1767348000], epoch(ix)
    bars = pd.DataFrame({"close": [1, 2]}, index=pd.to_datetime(["2026-01-01", "2026-01-02"]))
    assert len(completed(bars, "SET", pd.Timestamp("2026-01-02 11:00", tz="Asia/Bangkok"))) == 1
    assert len(completed(bars, "SET", pd.Timestamp("2026-01-02 18:00", tz="Asia/Bangkok"))) == 2
    print("build self-check ok")

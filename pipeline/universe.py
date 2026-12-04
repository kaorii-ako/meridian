"""Build the daily ticker universe: NASDAQ (nasdaqlisted.txt) + SET/mai (SET listed-company file)."""
import io
import json
import re
import sys
from datetime import date
from pathlib import Path

import pandas as pd
import requests

NASDAQ_URL = "https://www.nasdaqtrader.com/dynamic/SymDir/nasdaqlisted.txt"
SET_URL = "https://www.set.or.th/dat/eod/listedcompany/static/listedCompanies_{}.xls"
UA = {"User-Agent": "Mozilla/5.0 (Meridian daily build)"}
NON_COMMON = re.compile(r"\b(?:warrants?|units?|rights?|preferred|notes?|debentures?|subordinated)\b", re.I)
from common import STATE as _S
STATE = _S / "universe.json"


def get(url):
    r = requests.get(url, headers=UA, timeout=60)
    r.raise_for_status()
    return r


def nasdaq():
    df = pd.read_csv(io.StringIO(get(NASDAQ_URL).text), sep="|", dtype=str, keep_default_na=False)
    df = df[~df["Symbol"].str.startswith("File Creation Time")]
    df = df[df["Test Issue"] == "N"]
    etf = df["ETF"] == "Y"
    df = df[etf | ~df["Security Name"].str.contains(NON_COMMON)]
    return {
        r.Symbol: {
            "ex": "NASDAQ",
            "yf": r.Symbol.replace(".", "-"),
            "name": r._2.split(" - ")[0].strip(),
            "etf": r.ETF == "Y",
        }
        for r in df.itertuples()
    }


def set_table(lang):
    html = get(SET_URL.format(lang)).content.decode("tis-620")
    t = pd.read_html(io.StringIO(html), header=1)[0]
    return t.dropna(subset=[t.columns[0]])


def set_mai():
    en = set_table("en_US")
    th = set_table("th_TH")
    th_names = dict(zip(th.iloc[:, 0], th.iloc[:, 1]))
    return {
        r.Symbol: {
            "ex": "mai" if str(r.Market).strip().lower() == "mai" else "SET",
            "yf": f"{r.Symbol.replace(' ', '-')}.BK",
            "name": r.Company,
            "name_th": th_names.get(r.Symbol),
            "set_ind": r.Industry if isinstance(r.Industry, str) else None,
            "set_sec": r.Sector if isinstance(r.Sector, str) and r.Sector.strip("- ") else None,
            "etf": False,
        }
        for r in en.itertuples()
    }


def merge(old, fresh, today):
    out = {}
    for key, rec in fresh.items():
        prev = old.get(key, {})
        out[key] = {**rec, "first_seen": prev.get("first_seen", today), "delisted": False}
    for key, prev in old.items():
        if key not in fresh:
            out[key] = {**prev, "delisted": True, "delisted_on": prev.get("delisted_on", today)}
    return out


def main():
    old = json.loads(STATE.read_text()) if STATE.exists() else {}
    fresh = {}
    for name, fn in (("NASDAQ", nasdaq), ("SET", set_mai)):
        try:
            fresh.update({f"{v['ex'] if v['ex'] == 'NASDAQ' else 'SET'}:{k}": v for k, v in fn().items()})
        except Exception as e:
            # A failed source must not mark its whole exchange delisted: keep yesterday's rows as-is.
            print(f"universe: {name} fetch failed ({e}); keeping previous list", file=sys.stderr)
            fresh.update({k: v for k, v in old.items() if (k.startswith("NASDAQ:") == (name == "NASDAQ")) and not v.get("delisted")})
    uni = merge(old, fresh, date.today().isoformat())
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(uni, ensure_ascii=False, indent=0, sort_keys=True))
    return uni


if __name__ == "__main__":
    u = main()
    live = [v for v in u.values() if not v["delisted"]]
    by = pd.Series([v["ex"] + (" ETF" if v["etf"] else "") for v in live]).value_counts()
    print(by.to_string(), f"\ndelisted: {len(u) - len(live)}")

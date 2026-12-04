"""Daily bars (full history, incremental) and 10-minute bars aggregated from yfinance 5m bars."""
import time

import pandas as pd
import yfinance as yf

from common import STATE, chunks, fail, retry

COLS = ["open", "high", "low", "close", "volume"]
SMAS = (10, 20, 50, 200)
TZ = {"NASDAQ": "America/New_York", "SET": "Asia/Bangkok", "mai": "Asia/Bangkok"}
DAILY = STATE / "daily.parquet"
INTRA = STATE / "intraday.parquet"
INTRA_KEEP_DAYS = 40


def download(syms, batch, **kw):
    out = {}
    for group in chunks(syms, batch):
        df = retry(
            lambda: yf.download(group, group_by="ticker", auto_adjust=True, progress=False, threads=True, **kw),
            what=f"download {kw}",
        )
        if df is None or df.empty:
            continue
        have = set(df.columns.get_level_values(0))
        for s in group:
            if s in have:
                x = df[s].rename(columns=str.lower)[COLS].dropna(subset=["close"])
                if len(x):
                    out[s] = x
        time.sleep(1)
    return out


def load(path):
    if not path.exists():
        return {}
    df = pd.read_parquet(path)
    return {k: g.drop(columns="key").set_index(g.columns[1]) for k, g in df.groupby("key", sort=False)}


def save(path, frames, index_name):
    parts = [f.rename_axis(index_name).reset_index().assign(key=k) for k, f in frames.items() if len(f)]
    df = pd.concat(parts, ignore_index=True)[["key", index_name, *COLS]]
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path.with_suffix(".tmp"), index=False)
    path.with_suffix(".tmp").replace(path)


def update_daily(uni, keys):
    frames = load(DAILY)
    yf_of = {k: uni[k]["yf"] for k in keys}
    known = [k for k in keys if k in frames]
    refetch = [k for k in keys if k not in frames]

    recent = download([yf_of[k] for k in known], 100, period="10d", interval="1d")
    for k in known:
        new = recent.get(yf_of[k])
        if new is None:
            if not uni[k].get("delisted"):
                fail(k, "daily", "no recent bars")
            continue
        new.index = pd.to_datetime(new.index).tz_localize(None).normalize()
        old = frames[k]
        overlap = old.index.intersection(new.index)
        if len(overlap) and ((old.loc[overlap, "close"] - new.loc[overlap, "close"]).abs() > 0.002 * new.loc[overlap, "close"].abs()).any():
            refetch.append(k)  # split or dividend re-adjusted the history
        else:
            frames[k] = pd.concat([old[old.index < new.index.min()], new])

    full = download([yf_of[k] for k in refetch], 40, period="max", interval="1d")
    for k in refetch:
        new = full.get(yf_of[k])
        if new is None:
            fail(k, "daily", "no history")
            continue
        new.index = pd.to_datetime(new.index).tz_localize(None).normalize()
        frames[k] = new
    print(f"daily: {len(known)} incremental, {len(refetch)} full refetch")
    save(DAILY, frames, "date")
    return frames


def to_10m(df5, tz):
    x = df5.copy()
    x.index = pd.to_datetime(x.index).tz_convert(tz).tz_localize(None)
    # Sessions open on 10-minute boundaries (09:30 NY; 10:00 and 14:30 BKK), so plain 10-min bins align with them.
    agg = x.resample("10min", label="left", closed="left").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}
    )
    return agg.dropna(subset=["close"])


def update_intraday(uni, keys):
    frames = load(INTRA)
    yf_of = {k: uni[k]["yf"] for k in keys}
    fresh = [k for k in keys if k not in frames]
    known = [k for k in keys if k in frames]
    got = download([yf_of[k] for k in known], 100, period="5d", interval="5m", prepost=False)
    got |= download([yf_of[k] for k in fresh], 100, period="60d", interval="5m", prepost=False)
    for k in keys:
        x = got.get(yf_of[k])
        if x is None:
            if not uni[k].get("delisted"):
                fail(k, "intraday", "no 5m bars")
            continue
        new = to_10m(x, TZ[uni[k]["ex"]])
        old = frames.get(k)
        merged = new if old is None else pd.concat([old[old.index < new.index.min()], new])
        days = merged.index.normalize().unique()
        frames[k] = merged[merged.index >= days[-INTRA_KEEP_DAYS:].min()]
    save(INTRA, frames, "ts")
    return frames


def with_smas(df):
    out = df.copy()
    for n in SMAS:
        out[f"sma{n}"] = df["close"].rolling(n, min_periods=n).mean()
    return out


if __name__ == "__main__":
    idx = pd.date_range("2026-01-05 09:30", periods=6, freq="5min", tz="America/New_York")
    df = pd.DataFrame({"open": [1, 2, 3, 4, 5, 6], "high": [2, 3, 4, 5, 6, 7], "low": [0, 1, 2, 3, 4, 5], "close": [1.5, 2.5, 3.5, 4.5, 5.5, 6.5], "volume": [10] * 6}, index=idx)
    m = to_10m(df, "America/New_York")
    assert list(m.index.strftime("%H:%M")) == ["09:30", "09:40", "09:50"], m.index
    assert m.iloc[0].tolist() == [1, 3, 0, 2.5, 20], m.iloc[0]
    s = with_smas(pd.DataFrame({"close": range(1, 11)}, dtype=float))
    assert s["sma10"].iloc[-1] == 5.5 and pd.isna(s["sma10"].iloc[-2])
    print("prices self-check ok")

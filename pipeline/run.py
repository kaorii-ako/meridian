"""Daily job: universe -> prices -> details -> static site data. Set MERIDIAN_SAMPLE=20 to test on N tickers per exchange."""
import os
import sys
import time

import yfinance as yf

import build
import details
import prices
import universe
from common import FAILED, OUT, rnd


def usdthb():
    try:
        return rnd(yf.download("THB=X", period="5d", interval="1d", progress=False, auto_adjust=True)["Close"].dropna().iloc[-1].item())
    except Exception as e:
        print(f"[warn] FX: {e}", file=sys.stderr)
        return None


def main():
    t0 = time.time()
    uni = universe.main()
    sample = int(os.environ.get("MERIDIAN_SAMPLE", 0))
    if sample:
        pick = {}
        for k, u in sorted(uni.items()):
            g = (u["ex"] == "NASDAQ", u["etf"])
            if not u["delisted"] and sum(1 for q in pick.values() if q == g) < (2 if u["etf"] else sample):
                pick[k] = g
        uni = {k: uni[k] for k in pick}
    live = [k for k, u in uni.items() if not u["delisted"]]
    print(f"universe: {len(uni)} keys, {len(live)} live ({time.time() - t0:.0f}s)")

    daily = prices.update_daily(uni, live)
    print(f"daily done ({time.time() - t0:.0f}s)")
    intra = prices.update_intraday(uni, live)
    print(f"intraday done ({time.time() - t0:.0f}s)")
    det = details.update(uni, [k for k in live if k in daily])
    print(f"details done ({time.time() - t0:.0f}s)")
    meta = build.build(uni, daily, intra, det, usdthb())
    print(f"build done ({time.time() - t0:.0f}s): {meta}")
    print(f"failed: {len(FAILED)}; output in {OUT}")


if __name__ == "__main__":
    main()

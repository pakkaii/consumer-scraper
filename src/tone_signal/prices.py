"""Daily share prices for the share-price exploration, downloaded once from Yahoo Finance with yfinance.

  uv run python -m tone_signal.prices

yfinance is an unofficial library; Yahoo's terms do not allow automated collection. The owner approved using it
on 18 Dec 2026 for personal research (ASSUMPTIONS.md). One request per ticker, no retries: if Yahoo refuses or
limits a request, the script stops and says so. Prices are adjusted for splits and dividends. Files go to
data/raw/prices/ (git-ignored).
"""

from __future__ import annotations

import sys

from tone_signal.settings import ROOT

OUT = ROOT / "data" / "raw" / "prices"
START, END = "2013-12-01", "2024-01-01"

# company -> (ticker, home-market index ticker)
TICKERS = {
    "Turtle Beach": ("TBCH", "^GSPC"), "GoPro": ("GPRO", "^GSPC"), "Garmin": ("GRMN", "^GSPC"),
    "Nintendo": ("7974.T", "^N225"), "Pilot": ("7846.T", "^N225"), "Brother": ("6448.T", "^N225"),
    "Nikon": ("7731.T", "^N225"), "Spigen": ("192440.KQ", "^KQ11"), "Koss": ("KOSS", "^GSPC"),
    "Roku": ("ROKU", "^GSPC"), "Fitbit": ("FIT", "^GSPC"), "Arlo": ("ARLO", "^GSPC"), "Logitech": ("LOGI", "^GSPC"),
}
FALLBACK = {"TBCH": "HEAR"}          # Turtle Beach's ticker before 2024


def fetch(ticker: str):
    import yfinance as yf
    yf.config.debug.hide_exceptions = False
    frame = yf.Ticker(ticker).history(start=START, end=END, interval="1d", auto_adjust=True)
    return frame


def run() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    wanted = sorted({t for pair in TICKERS.values() for t in pair})
    for ticker in wanted:
        path = OUT / f"{ticker}.csv"
        if path.exists() and len(path.read_text(encoding="utf-8").splitlines()) > 1:
            print(f"{ticker}: already downloaded")
            continue
        tried = [ticker] + ([FALLBACK[ticker]] if ticker in FALLBACK else [])
        for name in tried:
            try:
                frame = fetch(name)
            except Exception as error:                      # noqa: BLE001 - report and stop on refusals
                text = str(error)
                if any(word in text.lower() for word in ("rate limit", "too many requests", "401", "403", "unauthorized")):
                    print(f"STOPPED: Yahoo refused or limited the request for {name}: {text[:200]}")
                    return 1
                print(f"{name}: no data ({text[:120]})")
                continue
            if frame.empty:
                print(f"{name}: no data")
                continue
            frame = frame[["Close"]].copy()
            frame.index = frame.index.strftime("%Y-%m-%d")
            frame.to_csv(path, index_label="date")
            print(f"{ticker}: {len(frame)} days, {frame.index[0]} to {frame.index[-1]} (as {name})")
            break
    return 0


if __name__ == "__main__":
    sys.exit(run())

import os
import json
from datetime import datetime, timezone, timedelta
import yfinance as yf
import pandas as pd

IST = timezone(timedelta(hours=5, minutes=30))

def get_nifty500_symbols():
    try:
        df = pd.read_csv("nifty500.csv")
        return [f"{sym.strip()}.NS" for sym in df["Symbol"].dropna().tolist()]
    except Exception:
        return [
            "RELIANCE.NS", "TCS.NS", "HDFCBANK.NS", "ICICIBANK.NS",
            "INFY.NS", "BHARTIARTL.NS", "SBIN.NS", "LT.NS", "ITC.NS", "BAJFINANCE.NS"
        ]

def detect_railroad_pattern(df, body_similarity=0.80, min_atr_mult=1.0):
    if len(df) < 20:
        return None

    high_low = df["High"] - df["Low"]
    high_close = (df["High"] - df["Close"].shift()).abs()
    low_close = (df["Low"] - df["Close"].shift()).abs()
    tr = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
    atr = tr.rolling(14).mean().iloc[-1]

    ema50 = df["Close"].ewm(span=50, adjust=False).mean().iloc[-1]

    c1 = df.iloc[-2]
    c2 = df.iloc[-1]

    body1 = abs(float(c1["Close"]) - float(c1["Open"]))
    body2 = abs(float(c2["Close"]) - float(c2["Open"]))

    if body1 == 0 or body2 == 0 or pd.isna(atr):
        return None

    ratio = min(body1, body2) / max(body1, body2)
    if ratio < body_similarity:
        return None
    if not (body1 >= float(atr) * min_atr_mult and body2 >= float(atr) * min_atr_mult):
        return None

    c1_open, c1_close = float(c1["Open"]), float(c1["Close"])
    c2_open, c2_close = float(c2["Open"]), float(c2["Close"])
    c1_low, c2_low = float(c1["Low"]), float(c2["Low"])
    c1_high, c2_high = float(c1["High"]), float(c2["High"])

    # Bullish Railroad
    if c1_close < c1_open and c2_close > c2_open:
        return {
            "Signal": "Bullish",
            "Close": round(c2_close, 2),
            "Entry": round(c2_high, 2),
            "StopLoss": round(min(c1_low, c2_low), 2),
            "BodyRatio": round(ratio * 100, 1),
            "Trend": "Above 50 EMA" if c2_close > float(ema50) else "Below 50 EMA",
            "CandleDate": str(df.index[-1].date())
        }

    # Bearish Railroad
    if c1_close > c1_open and c2_close < c2_open:
        return {
            "Signal": "Bearish",
            "Close": round(c2_close, 2),
            "Entry": round(c2_low, 2),
            "StopLoss": round(max(c1_high, c2_high), 2),
            "BodyRatio": round(ratio * 100, 1),
            "Trend": "Above 50 EMA" if c2_close > float(ema50) else "Below 50 EMA",
            "CandleDate": str(df.index[-1].date())
        }

    return None

def run_scan():
    symbols = get_nifty500_symbols()
    results = []
    chunk_size = 50

    for i in range(0, len(symbols), chunk_size):
        chunk = symbols[i:i + chunk_size]
        data = yf.download(chunk, period="6mo", interval="1d", group_by="ticker", progress=False)

        for sym in chunk:
            try:
                df = data[sym].dropna() if len(chunk) > 1 else data.dropna()
                res = detect_railroad_pattern(df, body_similarity=0.80, min_atr_mult=1.0)
                if res:
                    res["Symbol"] = sym.replace(".NS", "")
                    # Include last 45 candles for interactive chart on webpage
                    tail_df = df.tail(45)
                    res["Chart"] = {
                        "dates": [str(idx.date()) for idx in tail_df.index],
                        "open": [round(float(x), 2) for x in tail_df["Open"]],
                        "high": [round(float(x), 2) for x in tail_df["High"]],
                        "low": [round(float(x), 2) for x in tail_df["Low"]],
                        "close": [round(float(x), 2) for x in tail_df["Close"]],
                    }
                    results.append(res)
            except Exception:
                continue

    now_ist = datetime.now(IST).strftime("%d %b %Y, %I:%M %p IST")
    payload = {
        "updated_at": now_ist,
        "total_scanned": len(symbols),
        "matches_count": len(results),
        "setups": results
    }

    with open("results.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)

    print(f"Scan complete at {now_ist}. Found {len(results)} setups out of {len(symbols)} stocks.")

if __name__ == "__main__":
    run_scan()

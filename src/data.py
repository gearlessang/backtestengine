"""
Data Fetcher — Downloads OHLCV data from Binance Futures public API.
Supports single and multi-symbol fetches with caching.
"""

import os
import requests
import pandas as pd
import numpy as np
from datetime import datetime
from typing import Optional
from config import Config


def fetch_ohlcv(
    symbol: str = "SOLUSDT",
    interval: str = "1h",
    limit: int = 1000,
    start_time: Optional[int] = None,
    end_time: Optional[int] = None,
) -> pd.DataFrame:
    """
    Fetch OHLCV candlestick data from Binance Futures.

    Args:
        symbol   : Trading pair (e.g. SOLUSDT)
        interval : Candlestick interval (1m, 5m, 15m, 1h, 4h, 1d)
        limit    : Max candles (1500 max on Binance)
        start_time : Unix ms timestamp for range start
        end_time   : Unix ms timestamp for range end

    Returns:
        DataFrame with OHLCV columns and computed indicators
    """
    url = f"{Config.BASE_URL}/fapi/v1/klines"
    params: dict = {"symbol": symbol, "interval": interval, "limit": limit}
    if start_time:
        params["startTime"] = start_time
    if end_time:
        params["endTime"] = end_time

    try:
        resp = requests.get(url, params=params, timeout=15)
        resp.raise_for_status()
        raw = resp.json()
    except requests.RequestException as e:
        print(f"[ERROR] OHLCV fetch failed for {symbol}: {e}")
        return pd.DataFrame()

    df = pd.DataFrame(raw, columns=[
        "timestamp", "open", "high", "low", "close", "volume",
        "close_time", "quote_vol", "trades", "taker_buy_base",
        "taker_buy_quote", "ignore",
    ])
    df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms")
    for col in ["open", "high", "low", "close", "volume"]:
        df[col] = df[col].astype(float)

    df = df[["timestamp", "open", "high", "low", "close", "volume"]].copy()
    df = _add_indicators(df)
    df.reset_index(drop=True, inplace=True)
    return df


def _add_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """Compute technical indicators used by strategies."""
    c = df["close"]

    # SMAs
    for period in [9, 20, 50, 200]:
        df[f"sma_{period}"] = c.rolling(period).mean()

    # EMAs
    for period in [9, 21, 55]:
        df[f"ema_{period}"] = c.ewm(span=period, adjust=False).mean()

    # Bollinger Bands
    bb_mid = c.rolling(20).mean()
    bb_std = c.rolling(20).std()
    df["bb_upper"] = bb_mid + 2 * bb_std
    df["bb_lower"] = bb_mid - 2 * bb_std
    df["bb_mid"]   = bb_mid
    df["bb_width"] = (df["bb_upper"] - df["bb_lower"]) / bb_mid

    # RSI
    delta = c.diff()
    gain = delta.clip(lower=0).rolling(14).mean()
    loss = (-delta.clip(upper=0)).rolling(14).mean()
    rs = gain / loss.replace(0, np.nan)
    df["rsi"] = 100 - (100 / (1 + rs))

    # MACD
    ema12 = c.ewm(span=12, adjust=False).mean()
    ema26 = c.ewm(span=26, adjust=False).mean()
    df["macd"]        = ema12 - ema26
    df["macd_signal"] = df["macd"].ewm(span=9, adjust=False).mean()
    df["macd_hist"]   = df["macd"] - df["macd_signal"]

    # Stochastic
    low14  = df["low"].rolling(14).min()
    high14 = df["high"].rolling(14).max()
    df["stoch_k"] = 100 * (c - low14) / (high14 - low14).replace(0, np.nan)
    df["stoch_d"] = df["stoch_k"].rolling(3).mean()

    # ATR
    tr = np.maximum(
        df["high"] - df["low"],
        np.maximum(abs(df["high"] - c.shift()), abs(df["low"] - c.shift()))
    )
    df["atr"] = tr.rolling(14).mean()

    # Volume MA
    df["vol_ma"] = df["volume"].rolling(20).mean()
    df["vol_ratio"] = df["volume"] / df["vol_ma"]

    return df


def cache_data(df: pd.DataFrame, symbol: str, interval: str) -> str:
    """Save DataFrame to CSV cache in results directory."""
    os.makedirs(Config.RESULTS_DIR, exist_ok=True)
    path = os.path.join(Config.RESULTS_DIR, f"{symbol}_{interval}_cache.csv")
    df.to_csv(path, index=False)
    return path


def load_cached_data(symbol: str, interval: str) -> pd.DataFrame:
    """Load previously cached OHLCV data."""
    path = os.path.join(Config.RESULTS_DIR, f"{symbol}_{interval}_cache.csv")
    if os.path.exists(path):
        df = pd.read_csv(path, parse_dates=["timestamp"])
        return df
    return pd.DataFrame()

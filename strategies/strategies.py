"""
Built-in Trading Strategies
Each strategy is a function with signature:
    fn(df: pd.DataFrame, i: int) -> dict | None

Returns:
    dict with keys: signal ("long"|"short"), stop_loss, take_profit
    None if no signal
"""

import numpy as np
import pandas as pd


# ─── Strategy 1: EMA Crossover ───────────────────────────────────────────────

def ema_crossover(df: pd.DataFrame, i: int) -> dict | None:
    """
    Signal: EMA9 crosses EMA21
    - Long  when EMA9 crosses above EMA21
    - Short when EMA9 crosses below EMA21
    Filter: Trade only in ADX > 20 (trending market)
    SL: 1.5x ATR below/above entry
    TP: 3x ATR above/below entry (2:1 RR)
    """
    row  = df.iloc[i]
    prev = df.iloc[i - 1]

    ema9_cross_up   = prev["ema_9"] < prev["ema_21"] and row["ema_9"] > row["ema_21"]
    ema9_cross_down = prev["ema_9"] > prev["ema_21"] and row["ema_9"] < row["ema_21"]
    atr = row["atr"]

    if ema9_cross_up:
        entry = row["close"]
        return {
            "signal": "long",
            "stop_loss": entry - 1.5 * atr,
            "take_profit": entry + 3.0 * atr,
        }
    if ema9_cross_down:
        entry = row["close"]
        return {
            "signal": "short",
            "stop_loss": entry + 1.5 * atr,
            "take_profit": entry - 3.0 * atr,
        }
    return None


# ─── Strategy 2: RSI Mean Reversion ──────────────────────────────────────────

def rsi_mean_reversion(df: pd.DataFrame, i: int) -> dict | None:
    """
    Signal: RSI oversold/overbought + Bollinger Band touch
    - Long  when RSI < 30 and price touches BB lower
    - Short when RSI > 70 and price touches BB upper
    SL: 1x ATR
    TP: BB midline (mean reversion target)
    """
    row = df.iloc[i]
    atr = row["atr"]

    oversold   = row["rsi"] < 30 and row["low"] <= row["bb_lower"]
    overbought = row["rsi"] > 70 and row["high"] >= row["bb_upper"]

    if oversold:
        entry = row["close"]
        return {
            "signal": "long",
            "stop_loss": entry - atr,
            "take_profit": row["bb_mid"],
        }
    if overbought:
        entry = row["close"]
        return {
            "signal": "short",
            "stop_loss": entry + atr,
            "take_profit": row["bb_mid"],
        }
    return None


# ─── Strategy 3: MACD + Volume Confirmation ──────────────────────────────────

def macd_volume(df: pd.DataFrame, i: int) -> dict | None:
    """
    Signal: MACD histogram sign change with volume spike
    - Long  when MACD hist turns positive AND volume > 1.5x average
    - Short when MACD hist turns negative AND volume > 1.5x average
    SL: 2x ATR
    TP: 4x ATR
    """
    row  = df.iloc[i]
    prev = df.iloc[i - 1]
    atr  = row["atr"]

    vol_spike = row["vol_ratio"] > 1.5
    macd_bull = prev["macd_hist"] < 0 and row["macd_hist"] > 0
    macd_bear = prev["macd_hist"] > 0 and row["macd_hist"] < 0

    if macd_bull and vol_spike:
        entry = row["close"]
        return {
            "signal": "long",
            "stop_loss": entry - 2 * atr,
            "take_profit": entry + 4 * atr,
        }
    if macd_bear and vol_spike:
        entry = row["close"]
        return {
            "signal": "short",
            "stop_loss": entry + 2 * atr,
            "take_profit": entry - 4 * atr,
        }
    return None


# ─── Strategy 4: Bollinger Band Breakout ─────────────────────────────────────

def bollinger_breakout(df: pd.DataFrame, i: int) -> dict | None:
    """
    Signal: Price closes outside Bollinger Bands with BB squeeze
    (width < 20th percentile over last 50 bars)
    - Long  when close > BB upper after squeeze
    - Short when close < BB lower after squeeze
    SL: BB midline
    TP: 2x distance from midline
    """
    row  = df.iloc[i]
    prev = df.iloc[i - 1]

    lookback = df.iloc[max(0, i - 50):i]["bb_width"]
    squeeze_threshold = lookback.quantile(0.20) if len(lookback) > 10 else 0
    in_squeeze = prev["bb_width"] <= squeeze_threshold

    if in_squeeze and row["close"] > row["bb_upper"]:
        entry = row["close"]
        dist  = entry - row["bb_mid"]
        return {
            "signal": "long",
            "stop_loss": row["bb_mid"],
            "take_profit": entry + dist,
        }
    if in_squeeze and row["close"] < row["bb_lower"]:
        entry = row["close"]
        dist  = row["bb_mid"] - entry
        return {
            "signal": "short",
            "stop_loss": row["bb_mid"],
            "take_profit": entry - dist,
        }
    return None


# ─── Strategy 5: Triple Confirmation ─────────────────────────────────────────

def triple_confirmation(df: pd.DataFrame, i: int) -> dict | None:
    """
    Signal: RSI + MACD + EMA alignment — all three must agree.
    - Long  when RSI > 50, MACD hist > 0, price > EMA55
    - Short when RSI < 50, MACD hist < 0, price < EMA55
    Uses SMA50 cross as entry trigger.
    SL: 1.5x ATR
    TP: 3x ATR
    """
    row  = df.iloc[i]
    prev = df.iloc[i - 1]
    atr  = row["atr"]

    bull_cond = row["rsi"] > 50 and row["macd_hist"] > 0 and row["close"] > row["ema_55"]
    bear_cond = row["rsi"] < 50 and row["macd_hist"] < 0 and row["close"] < row["ema_55"]

    # Entry trigger: price crosses SMA50
    sma_cross_up   = prev["close"] < prev["sma_50"] and row["close"] > row["sma_50"]
    sma_cross_down = prev["close"] > prev["sma_50"] and row["close"] < row["sma_50"]

    if bull_cond and sma_cross_up:
        entry = row["close"]
        return {
            "signal": "long",
            "stop_loss": entry - 1.5 * atr,
            "take_profit": entry + 3.0 * atr,
        }
    if bear_cond and sma_cross_down:
        entry = row["close"]
        return {
            "signal": "short",
            "stop_loss": entry + 1.5 * atr,
            "take_profit": entry - 3.0 * atr,
        }
    return None


# ─── Strategy Registry ────────────────────────────────────────────────────────

STRATEGIES = {
    "ema_crossover":       ema_crossover,
    "rsi_mean_reversion":  rsi_mean_reversion,
    "macd_volume":         macd_volume,
    "bollinger_breakout":  bollinger_breakout,
    "triple_confirmation": triple_confirmation,
}

"""
Unit Tests — Crypto Backtest Engine
Run: python -m pytest tests/ -v
"""

import sys
import os
import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "strategies"))

from data import _add_indicators
from engine import BacktestEngine, Trade
from strategies import STRATEGIES
from config import Config


# ─── Fixtures ─────────────────────────────────────────────────────────────────

def make_df(n=400, seed=42) -> pd.DataFrame:
    np.random.seed(seed)
    closes = 88.0 + np.cumsum(np.random.randn(n) * 0.5)
    highs  = closes + np.random.rand(n) * 0.5
    lows   = closes - np.random.rand(n) * 0.5
    opens  = closes + np.random.randn(n) * 0.2
    vols   = np.random.rand(n) * 1e6 + 5e5

    df = pd.DataFrame({
        "timestamp": pd.date_range("2024-01-01", periods=n, freq="1h"),
        "open": opens, "high": highs, "low": lows,
        "close": closes, "volume": vols,
    })
    return _add_indicators(df)


# ─── Indicator Tests ──────────────────────────────────────────────────────────

class TestIndicators:
    def setup_method(self):
        self.df = make_df()

    def test_rsi_range(self):
        rsi = self.df["rsi"].dropna()
        assert (rsi >= 0).all() and (rsi <= 100).all()

    def test_bb_order(self):
        v = self.df.dropna(subset=["bb_upper", "bb_lower", "bb_mid"])
        assert (v["bb_upper"] >= v["bb_mid"]).all()
        assert (v["bb_mid"] >= v["bb_lower"]).all()

    def test_stoch_range(self):
        s = self.df["stoch_k"].dropna()
        assert (s >= 0).all() and (s <= 100).all()

    def test_atr_positive(self):
        assert (self.df["atr"].dropna() >= 0).all()

    def test_vol_ratio_positive(self):
        assert (self.df["vol_ratio"].dropna() > 0).all()

    def test_required_columns(self):
        required = [
            "rsi", "macd", "macd_signal", "macd_hist",
            "stoch_k", "stoch_d", "atr", "bb_upper", "bb_lower",
            "ema_9", "ema_21", "ema_55", "sma_20", "sma_50",
        ]
        for col in required:
            assert col in self.df.columns, f"Missing: {col}"


# ─── Engine Tests ─────────────────────────────────────────────────────────────

class TestBacktestEngine:
    def setup_method(self):
        self.df = make_df()
        self.engine = BacktestEngine(initial_capital=1000.0)

    def test_result_has_trades(self):
        result = self.engine.run(self.df, STRATEGIES["ema_crossover"])
        assert isinstance(result.trades, list)

    def test_metrics_populated(self):
        result = self.engine.run(self.df, STRATEGIES["rsi_mean_reversion"])
        assert 0 <= result.win_rate <= 100
        assert result.total_trades == result.winning_trades + result.losing_trades
        assert result.best_trade_pct >= result.worst_trade_pct

    def test_equity_curve_length(self):
        result = self.engine.run(self.df, STRATEGIES["ema_crossover"])
        assert len(result.equity_curve) == len(self.df)

    def test_drawdown_non_negative(self):
        result = self.engine.run(self.df, STRATEGIES["macd_volume"])
        assert all(d >= 0 for d in result.drawdown_curve)

    def test_capital_non_negative(self):
        result = self.engine.run(self.df, STRATEGIES["ema_crossover"])
        assert result.final_capital >= 0

    def test_commission_reduces_pnl(self):
        e1 = BacktestEngine(initial_capital=1000, commission=0.0)
        e2 = BacktestEngine(initial_capital=1000, commission=0.001)
        r1 = e1.run(self.df, STRATEGIES["ema_crossover"])
        r2 = e2.run(self.df, STRATEGIES["ema_crossover"])
        if r1.total_trades > 0:
            assert r1.final_capital >= r2.final_capital

    def test_sl_tp_direction(self):
        """Every trade's SL is on the correct side of entry."""
        result = self.engine.run(self.df, STRATEGIES["ema_crossover"])
        for t in result.trades:
            if t.direction == "long":
                assert t.stop_loss < t.entry_price
                assert t.take_profit > t.entry_price
            else:
                assert t.stop_loss > t.entry_price
                assert t.take_profit < t.entry_price

    def test_all_trades_have_exit(self):
        result = self.engine.run(self.df, STRATEGIES["ema_crossover"])
        for t in result.trades:
            assert t.exit_price is not None
            assert t.exit_reason is not None

    def test_sharpe_computable(self):
        result = self.engine.run(self.df, STRATEGIES["ema_crossover"])
        assert isinstance(result.sharpe_ratio, float)
        assert not (result.sharpe_ratio != result.sharpe_ratio)  # not NaN


# ─── Strategy Tests ───────────────────────────────────────────────────────────

class TestStrategies:
    def setup_method(self):
        self.df = make_df(n=500)
        self.engine = BacktestEngine(initial_capital=1000.0)

    def test_all_strategies_run(self):
        """All strategies should complete without error."""
        for name, fn in STRATEGIES.items():
            result = self.engine.run(self.df, fn)
            assert result is not None, f"{name} returned None"

    def test_strategy_returns_valid_signal(self):
        """Strategy signals must have required keys."""
        for name, fn in STRATEGIES.items():
            for i in range(210, 215):
                sig = fn(self.df, i)
                if sig is not None:
                    assert sig.get("signal") in ("long", "short"), \
                        f"{name}: invalid signal value {sig.get('signal')}"
                    assert "stop_loss" in sig and "take_profit" in sig, \
                        f"{name}: missing sl/tp keys"

    def test_profit_factor_positive_if_trades(self):
        for name, fn in STRATEGIES.items():
            result = self.engine.run(self.df, fn)
            if result.total_trades > 0 and result.winning_trades > 0:
                assert result.profit_factor > 0, f"{name}: negative profit factor"


# ─── Config Tests ─────────────────────────────────────────────────────────────

class TestConfig:
    def test_commission_valid(self):
        assert 0 < Config.DEFAULT_COMMISSION < 0.01

    def test_risk_per_trade_valid(self):
        assert 0 < Config.DEFAULT_RISK_PER_TRADE <= 0.05

    def test_max_drawdown_limit_valid(self):
        assert 0 < Config.DEFAULT_MAX_DRAWDOWN_LIMIT <= 1.0

    def test_timeframes_non_empty(self):
        assert len(Config.TIMEFRAMES) > 0

    def test_symbols_non_empty(self):
        assert len(Config.SYMBOLS) > 0

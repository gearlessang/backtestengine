"""
Core Backtest Engine
Simulates trade execution on historical OHLCV data with:
- Commission & slippage modeling
- Position sizing (fixed risk %)
- Stop-loss / take-profit management
- Max drawdown circuit breaker
- Full trade log output
"""

import pandas as pd
import numpy as np
from dataclasses import dataclass, field
from typing import Optional
from config import Config


# ─── Data Structures ─────────────────────────────────────────────────────────

@dataclass
class Trade:
    entry_time: pd.Timestamp
    entry_price: float
    direction: str          # "long" | "short"
    size: float             # position size in USD
    stop_loss: float
    take_profit: float
    exit_time: Optional[pd.Timestamp] = None
    exit_price: Optional[float] = None
    exit_reason: Optional[str] = None   # "sl" | "tp" | "signal" | "eod"
    pnl: float = 0.0
    pnl_pct: float = 0.0
    commission: float = 0.0


@dataclass
class BacktestResult:
    symbol: str
    interval: str
    strategy: str
    initial_capital: float
    final_capital: float
    trades: list = field(default_factory=list)

    # Performance metrics (computed after run)
    total_return_pct: float = 0.0
    cagr: float = 0.0
    sharpe_ratio: float = 0.0
    sortino_ratio: float = 0.0
    max_drawdown_pct: float = 0.0
    win_rate: float = 0.0
    profit_factor: float = 0.0
    avg_trade_pct: float = 0.0
    best_trade_pct: float = 0.0
    worst_trade_pct: float = 0.0
    total_trades: int = 0
    winning_trades: int = 0
    losing_trades: int = 0
    avg_hold_bars: float = 0.0
    equity_curve: list = field(default_factory=list)
    drawdown_curve: list = field(default_factory=list)


# ─── Engine ──────────────────────────────────────────────────────────────────

class BacktestEngine:
    """
    Event-driven backtest engine. Iterates bar-by-bar and executes
    trades based on signals from a strategy function.
    """

    def __init__(
        self,
        initial_capital: float = Config.DEFAULT_INITIAL_CAPITAL,
        commission: float = Config.DEFAULT_COMMISSION,
        slippage: float = Config.DEFAULT_SLIPPAGE,
        risk_per_trade: float = Config.DEFAULT_RISK_PER_TRADE,
        max_drawdown_limit: float = Config.DEFAULT_MAX_DRAWDOWN_LIMIT,
    ):
        self.initial_capital = initial_capital
        self.commission = commission
        self.slippage = slippage
        self.risk_per_trade = risk_per_trade
        self.max_drawdown_limit = max_drawdown_limit

    def _calc_position_size(self, capital: float, entry: float, stop: float) -> float:
        """Risk-based position sizing."""
        risk_amt = capital * self.risk_per_trade
        stop_dist = abs(entry - stop)
        if stop_dist == 0:
            return 0.0
        units = risk_amt / stop_dist
        return min(units * entry, capital)  # cap at full capital

    def _apply_slippage(self, price: float, direction: str, is_entry: bool) -> float:
        """Apply slippage to entry/exit prices."""
        slip = self.slippage
        if direction == "long":
            return price * (1 + slip) if is_entry else price * (1 - slip)
        else:
            return price * (1 - slip) if is_entry else price * (1 + slip)

    def _calc_commission(self, size: float) -> float:
        return size * self.commission * 2  # entry + exit

    def run(
        self,
        df: pd.DataFrame,
        strategy_fn,
        symbol: str = "SOLUSDT",
        interval: str = "1h",
    ) -> BacktestResult:
        """
        Execute backtest.

        Args:
            df          : OHLCV + indicators DataFrame
            strategy_fn : Function(df, i) → dict with keys:
                          signal ("long"|"short"|None),
                          stop_loss (float), take_profit (float)
            symbol      : Asset name
            interval    : Timeframe label

        Returns:
            BacktestResult with full trade log and metrics
        """
        capital = self.initial_capital
        peak_capital = capital
        equity_curve = []
        drawdown_curve = []
        trades: list[Trade] = []
        open_trade: Optional[Trade] = None
        halted = False

        for i in range(len(df)):
            row = df.iloc[i]
            equity_curve.append(capital)

            # Drawdown tracking
            peak_capital = max(peak_capital, capital)
            current_dd = (peak_capital - capital) / peak_capital
            drawdown_curve.append(current_dd)

            # Circuit breaker
            if current_dd >= self.max_drawdown_limit and not halted:
                print(f"[ENGINE] Max drawdown {current_dd:.1%} hit at bar {i} — halting.")
                halted = True
                if open_trade:
                    capital, open_trade = self._close_trade(
                        open_trade, row["close"], row["timestamp"], "max_dd", capital
                    )
                    trades.append(open_trade)
                    open_trade = None

            if halted:
                continue

            # Check open trade for SL/TP
            if open_trade:
                closed, reason = self._check_sl_tp(open_trade, row)
                if closed:
                    exit_price = (
                        open_trade.stop_loss if reason == "sl" else open_trade.take_profit
                    )
                    capital, open_trade = self._close_trade(
                        open_trade, exit_price, row["timestamp"], reason, capital
                    )
                    trades.append(open_trade)
                    open_trade = None
                    continue

            # Skip first 200 bars (indicator warmup)
            if i < 200:
                continue

            # Get strategy signal
            try:
                signal = strategy_fn(df, i)
            except Exception as e:
                print(f"[ENGINE] Strategy error at bar {i}: {e}")
                continue

            if signal is None or signal.get("signal") is None:
                continue

            # Close opposite trade on new signal
            if open_trade and open_trade.direction != signal["signal"]:
                capital, open_trade = self._close_trade(
                    open_trade, row["close"], row["timestamp"], "signal", capital
                )
                trades.append(open_trade)
                open_trade = None

            # Open new trade
            if open_trade is None:
                direction = signal["signal"]
                entry = self._apply_slippage(row["close"], direction, is_entry=True)
                sl = signal.get("stop_loss", entry * 0.98 if direction == "long" else entry * 1.02)
                tp = signal.get("take_profit", entry * 1.03 if direction == "long" else entry * 0.97)
                size = self._calc_position_size(capital, entry, sl)
                comm = self._calc_commission(size)
                capital -= comm

                open_trade = Trade(
                    entry_time=row["timestamp"],
                    entry_price=entry,
                    direction=direction,
                    size=size,
                    stop_loss=sl,
                    take_profit=tp,
                    commission=comm,
                )

        # Close any remaining trade at end
        if open_trade:
            capital, open_trade = self._close_trade(
                open_trade, df.iloc[-1]["close"], df.iloc[-1]["timestamp"], "eod", capital
            )
            trades.append(open_trade)

        result = BacktestResult(
            symbol=symbol,
            interval=interval,
            strategy=strategy_fn.__name__,
            initial_capital=self.initial_capital,
            final_capital=capital,
            trades=trades,
            equity_curve=equity_curve,
            drawdown_curve=drawdown_curve,
        )
        self._compute_metrics(result)
        return result

    def _check_sl_tp(self, trade: Trade, row: pd.Series) -> tuple[bool, str]:
        """Check if stop-loss or take-profit was hit during the bar."""
        if trade.direction == "long":
            if row["low"] <= trade.stop_loss:
                return True, "sl"
            if row["high"] >= trade.take_profit:
                return True, "tp"
        else:
            if row["high"] >= trade.stop_loss:
                return True, "sl"
            if row["low"] <= trade.take_profit:
                return True, "tp"
        return False, ""

    def _close_trade(
        self, trade: Trade, exit_price: float,
        exit_time: pd.Timestamp, reason: str, capital: float
    ) -> tuple[float, Trade]:
        """Finalize trade PnL and update capital."""
        exit_price = self._apply_slippage(exit_price, trade.direction, is_entry=False)
        units = trade.size / trade.entry_price

        if trade.direction == "long":
            raw_pnl = (exit_price - trade.entry_price) * units
        else:
            raw_pnl = (trade.entry_price - exit_price) * units

        trade.exit_time = exit_time
        trade.exit_price = exit_price
        trade.exit_reason = reason
        trade.pnl = raw_pnl - trade.commission
        trade.pnl_pct = trade.pnl / trade.size * 100
        capital += trade.pnl
        return capital, trade

    def _compute_metrics(self, result: BacktestResult) -> None:
        """Compute all performance statistics."""
        trades = result.trades
        if not trades:
            return

        result.total_trades = len(trades)
        pnls = [t.pnl for t in trades]
        pnl_pcts = [t.pnl_pct for t in trades]
        wins = [p for p in pnls if p > 0]
        losses = [p for p in pnls if p <= 0]

        result.winning_trades = len(wins)
        result.losing_trades = len(losses)
        result.win_rate = len(wins) / len(trades) * 100
        result.total_return_pct = (result.final_capital - result.initial_capital) / result.initial_capital * 100
        result.max_drawdown_pct = max(result.drawdown_curve) * 100 if result.drawdown_curve else 0
        result.avg_trade_pct = float(np.mean(pnl_pcts)) if pnl_pcts else 0
        result.best_trade_pct = max(pnl_pcts) if pnl_pcts else 0
        result.worst_trade_pct = min(pnl_pcts) if pnl_pcts else 0
        result.profit_factor = sum(wins) / abs(sum(losses)) if losses else float("inf")

        # Hold time
        hold_bars = []
        for t in trades:
            if t.exit_time and t.entry_time:
                delta = (t.exit_time - t.entry_time).total_seconds()
                hold_bars.append(delta / 3600)
        result.avg_hold_bars = float(np.mean(hold_bars)) if hold_bars else 0

        # Sharpe (annualized, assuming hourly bars)
        if len(pnl_pcts) > 1:
            ret_series = np.array(pnl_pcts) / 100
            annual_factor = np.sqrt(365 * 24)
            result.sharpe_ratio = float(
                np.mean(ret_series) / np.std(ret_series) * annual_factor
            ) if np.std(ret_series) > 0 else 0

            # Sortino
            neg_rets = ret_series[ret_series < 0]
            downside_std = np.std(neg_rets) if len(neg_rets) > 0 else 1e-9
            result.sortino_ratio = float(np.mean(ret_series) / downside_std * annual_factor)

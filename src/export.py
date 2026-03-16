"""
CSV Export & Report Generator
Saves backtest results and trade logs to /results directory.
"""

import os
import csv
import json
from datetime import datetime
from dataclasses import asdict
from engine import BacktestResult, Trade
from config import Config


def export_results(result: BacktestResult, tag: str = "") -> dict[str, str]:
    """
    Export backtest results to CSV and JSON.

    Args:
        result : BacktestResult object
        tag    : Optional suffix for filenames

    Returns:
        Dict with paths to generated files
    """
    os.makedirs(Config.RESULTS_DIR, exist_ok=True)
    ts = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    prefix = f"{result.symbol}_{result.strategy}_{ts}"
    if tag:
        prefix = f"{prefix}_{tag}"

    paths = {}

    # --- Summary CSV ---
    summary_path = os.path.join(Config.RESULTS_DIR, f"{prefix}_summary.csv")
    summary_data = {
        "symbol":           result.symbol,
        "interval":         result.interval,
        "strategy":         result.strategy,
        "initial_capital":  result.initial_capital,
        "final_capital":    round(result.final_capital, 2),
        "total_return_pct": round(result.total_return_pct, 2),
        "max_drawdown_pct": round(result.max_drawdown_pct, 2),
        "sharpe_ratio":     round(result.sharpe_ratio, 3),
        "sortino_ratio":    round(result.sortino_ratio, 3),
        "win_rate":         round(result.win_rate, 2),
        "profit_factor":    round(result.profit_factor, 3),
        "total_trades":     result.total_trades,
        "winning_trades":   result.winning_trades,
        "losing_trades":    result.losing_trades,
        "avg_trade_pct":    round(result.avg_trade_pct, 3),
        "best_trade_pct":   round(result.best_trade_pct, 3),
        "worst_trade_pct":  round(result.worst_trade_pct, 3),
        "avg_hold_hours":   round(result.avg_hold_bars, 2),
    }

    with open(summary_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=summary_data.keys())
        writer.writeheader()
        writer.writerow(summary_data)
    paths["summary"] = summary_path

    # --- Trade Log CSV ---
    trades_path = os.path.join(Config.RESULTS_DIR, f"{prefix}_trades.csv")
    if result.trades:
        trade_rows = []
        for t in result.trades:
            hold_h = round(
                (t.exit_time - t.entry_time).total_seconds() / 3600, 2
            ) if t.exit_time and t.entry_time else None

            trade_rows.append({
                "entry_time":   t.entry_time,
                "exit_time":    t.exit_time,
                "direction":    t.direction,
                "entry_price":  round(t.entry_price, 4),
                "exit_price":   round(t.exit_price, 4) if t.exit_price else None,
                "size_usd":     round(t.size, 2),
                "stop_loss":    round(t.stop_loss, 4),
                "take_profit":  round(t.take_profit, 4),
                "exit_reason":  t.exit_reason,
                "pnl_usd":      round(t.pnl, 4),
                "pnl_pct":      round(t.pnl_pct, 3),
                "commission":   round(t.commission, 4),
                "hold_hours":   hold_h,
            })

        with open(trades_path, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=trade_rows[0].keys())
            writer.writeheader()
            writer.writerows(trade_rows)
    paths["trades"] = trades_path

    # --- Equity Curve CSV ---
    equity_path = os.path.join(Config.RESULTS_DIR, f"{prefix}_equity.csv")
    with open(equity_path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["bar", "equity", "drawdown_pct"])
        for i, (eq, dd) in enumerate(zip(result.equity_curve, result.drawdown_curve)):
            writer.writerow([i, round(eq, 4), round(dd * 100, 4)])
    paths["equity"] = equity_path

    # --- JSON Summary ---
    json_path = os.path.join(Config.RESULTS_DIR, f"{prefix}_summary.json")
    with open(json_path, "w") as f:
        json.dump(summary_data, f, indent=2)
    paths["json"] = json_path

    print(f"[EXPORT] Results saved:")
    for k, v in paths.items():
        print(f"         {k:10s} → {v}")

    return paths


def print_summary(result: BacktestResult) -> None:
    """Print formatted performance summary to console."""
    win_icon  = "🟢" if result.total_return_pct > 0 else "🔴"
    dd_icon   = "🔴" if result.max_drawdown_pct > 15 else "🟡" if result.max_drawdown_pct > 8 else "🟢"
    pf_icon   = "🟢" if result.profit_factor > 1.5 else "🟡" if result.profit_factor > 1 else "🔴"
    sr_icon   = "🟢" if result.sharpe_ratio > 1.5 else "🟡" if result.sharpe_ratio > 0.5 else "🔴"

    print(f"""
╔══════════════════════════════════════════════════════════╗
║              BACKTEST RESULTS SUMMARY                   ║
╚══════════════════════════════════════════════════════════╝

  Symbol    : {result.symbol}
  Interval  : {result.interval}
  Strategy  : {result.strategy}

┌──────────────── PERFORMANCE ──────────────────────────────
│  {win_icon} Total Return    : {result.total_return_pct:+.2f}%
│     Initial Capital : ${result.initial_capital:,.2f}
│     Final Capital   : ${result.final_capital:,.2f}
│     Net PnL         : ${result.final_capital - result.initial_capital:+,.2f}
└───────────────────────────────────────────────────────────

┌──────────────── RISK METRICS ─────────────────────────────
│  {dd_icon} Max Drawdown    : -{result.max_drawdown_pct:.2f}%
│  {sr_icon} Sharpe Ratio    : {result.sharpe_ratio:.3f}
│     Sortino Ratio   : {result.sortino_ratio:.3f}
│  {pf_icon} Profit Factor   : {result.profit_factor:.3f}
└───────────────────────────────────────────────────────────

┌──────────────── TRADE STATS ──────────────────────────────
│  Total Trades       : {result.total_trades}
│  Win Rate           : {result.win_rate:.1f}%
│  Winners / Losers   : {result.winning_trades} / {result.losing_trades}
│  Avg Trade          : {result.avg_trade_pct:+.3f}%
│  Best Trade         : {result.best_trade_pct:+.3f}%
│  Worst Trade        : {result.worst_trade_pct:+.3f}%
│  Avg Hold (hours)   : {result.avg_hold_bars:.1f}h
└───────────────────────────────────────────────────────────
""")

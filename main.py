#!/usr/bin/env python3
"""
Crypto Backtest Engine — CLI Entry Point

Usage:
    python main.py                              # Run default backtest
    python main.py --strategy ema_crossover     # Select strategy
    python main.py --symbol BTCUSDT --tf 4h     # Different asset/timeframe
    python main.py --list-strategies            # Show available strategies
    python main.py --compare                    # Compare all strategies
    python main.py --dashboard                  # Launch web dashboard
    python main.py --telegram-test              # Test Telegram connection
"""

import argparse
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "strategies"))

from data import fetch_ohlcv
from engine import BacktestEngine
from export import print_summary, export_results
from telegram_alerts import TelegramAlert
from strategies import STRATEGIES
from config import Config


def run_single(args) -> None:
    """Run a single strategy backtest."""
    print(f"\n[INFO] Fetching {args.symbol} {args.tf} ({args.limit} candles)...")
    df = fetch_ohlcv(symbol=args.symbol, interval=args.tf, limit=args.limit)

    if df.empty:
        print("[ERROR] No data returned. Check your internet connection.")
        sys.exit(1)

    print(f"[INFO] Running strategy: {args.strategy}")
    engine = BacktestEngine(
        initial_capital=args.capital,
        risk_per_trade=args.risk / 100,
    )
    strategy_fn = STRATEGIES[args.strategy]
    result = engine.run(df, strategy_fn, symbol=args.symbol, interval=args.tf)

    print_summary(result)

    if not args.no_export:
        export_results(result)

    if args.telegram:
        bot = TelegramAlert()
        bot.send_backtest_summary(result)


def run_compare(args) -> None:
    """Run all strategies on the same data and print comparison."""
    print(f"\n[INFO] Fetching {args.symbol} {args.tf} ({args.limit} candles)...")
    df = fetch_ohlcv(symbol=args.symbol, interval=args.tf, limit=args.limit)

    if df.empty:
        print("[ERROR] No data returned.")
        sys.exit(1)

    print(f"\n[INFO] Comparing all {len(STRATEGIES)} strategies...\n")
    results = []

    for name, fn in STRATEGIES.items():
        engine = BacktestEngine(initial_capital=args.capital)
        result = engine.run(df, fn, symbol=args.symbol, interval=args.tf)
        results.append(result)

    # Sort by total return
    results.sort(key=lambda r: r.total_return_pct, reverse=True)

    print(f"{'STRATEGY':<25} {'RETURN':>8} {'MAX DD':>8} {'SHARPE':>8} {'WIN%':>7} {'PF':>6} {'TRADES':>7}")
    print("─" * 75)
    for r in results:
        icon = "🟢" if r.total_return_pct > 0 else "🔴"
        print(
            f"{icon} {r.strategy:<23} "
            f"{r.total_return_pct:>+7.2f}% "
            f"{r.max_drawdown_pct:>7.2f}% "
            f"{r.sharpe_ratio:>8.3f} "
            f"{r.win_rate:>6.1f}% "
            f"{r.profit_factor:>6.3f} "
            f"{r.total_trades:>7}"
        )

    best = results[0]
    print(f"\n🏆 Best strategy: {best.strategy} ({best.total_return_pct:+.2f}% return)")

    if args.telegram:
        bot = TelegramAlert()
        bot.send_custom(
            f"<b>📊 Strategy Comparison — {args.symbol} {args.tf}</b>\n\n"
            + "\n".join(
                f"{'🟢' if r.total_return_pct>0 else '🔴'} <b>{r.strategy}</b>: {r.total_return_pct:+.2f}% | WR {r.win_rate:.1f}%"
                for r in results
            )
        )


def launch_dashboard() -> None:
    """Launch the Plotly Dash web dashboard."""
    dashboard_path = os.path.join(os.path.dirname(__file__), "dashboard", "app.py")
    os.execv(sys.executable, [sys.executable, dashboard_path])


def main():
    parser = argparse.ArgumentParser(
        description="Crypto Backtest Engine — CLI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--strategy", default="ema_crossover",
                        choices=list(STRATEGIES.keys()),
                        help="Strategy to run (default: ema_crossover)")
    parser.add_argument("--symbol", default=Config.DEFAULT_SYMBOL,
                        help=f"Trading pair (default: {Config.DEFAULT_SYMBOL})")
    parser.add_argument("--tf", default=Config.DEFAULT_INTERVAL,
                        choices=Config.TIMEFRAMES,
                        help=f"Timeframe (default: {Config.DEFAULT_INTERVAL})")
    parser.add_argument("--capital", type=float, default=Config.DEFAULT_INITIAL_CAPITAL,
                        help=f"Initial capital in USD (default: {Config.DEFAULT_INITIAL_CAPITAL})")
    parser.add_argument("--risk", type=float, default=1.0,
                        help="Risk per trade in %% (default: 1.0)")
    parser.add_argument("--limit", type=int, default=500,
                        help="Number of candles to fetch (default: 500)")
    parser.add_argument("--compare", action="store_true",
                        help="Compare all strategies on same data")
    parser.add_argument("--list-strategies", action="store_true",
                        help="List all available strategies")
    parser.add_argument("--dashboard", action="store_true",
                        help="Launch interactive web dashboard")
    parser.add_argument("--telegram", action="store_true",
                        help="Send results to Telegram")
    parser.add_argument("--telegram-test", action="store_true",
                        help="Test Telegram bot connection")
    parser.add_argument("--no-export", action="store_true",
                        help="Skip CSV export")

    args = parser.parse_args()

    if args.list_strategies:
        print("\nAvailable strategies:")
        for name in STRATEGIES:
            print(f"  • {name}")
        return

    if args.telegram_test:
        TelegramAlert().test_connection()
        return

    if args.dashboard:
        launch_dashboard()
        return

    if args.compare:
        run_compare(args)
    else:
        run_single(args)


if __name__ == "__main__":
    main()

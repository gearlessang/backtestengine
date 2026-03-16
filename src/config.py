"""
Configuration for Crypto Backtest Engine.
"""


class Config:
    # Binance Futures public API
    BASE_URL = "https://fapi.binance.com"

    # Default settings
    DEFAULT_SYMBOL = "SOLUSDT"
    DEFAULT_INTERVAL = "1h"
    DEFAULT_INITIAL_CAPITAL = 1000.0   # USD
    DEFAULT_COMMISSION = 0.0004        # 0.04% taker fee (Binance Futures)
    DEFAULT_SLIPPAGE = 0.0002          # 0.02% slippage estimate

    # Risk management defaults
    DEFAULT_RISK_PER_TRADE = 0.01      # 1% of capital per trade
    DEFAULT_MAX_DRAWDOWN_LIMIT = 0.20  # halt if drawdown exceeds 20%

    # Results output
    RESULTS_DIR = "results"
    CSV_FILENAME = "backtest_results.csv"
    TRADES_FILENAME = "trades_log.csv"

    # Telegram (fill in your own)
    TELEGRAM_BOT_TOKEN = "YOUR_BOT_TOKEN_HERE"
    TELEGRAM_CHAT_ID = "YOUR_CHAT_ID_HERE"

    # Dashboard
    DASHBOARD_PORT = 8050
    DASHBOARD_HOST = "127.0.0.1"

    # Supported timeframes
    TIMEFRAMES = ["1m", "5m", "15m", "1h", "4h", "1d"]

    # Supported symbols (extend as needed)
    SYMBOLS = ["SOLUSDT", "BTCUSDT", "ETHUSDT", "BNBUSDT", "AVAXUSDT"]

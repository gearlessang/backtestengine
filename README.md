# 🔬 Crypto Backtest Engine

A professional-grade Python backtesting framework for crypto trading strategies on **Binance Futures** data, featuring an interactive Plotly Dash dashboard, CSV export, and Telegram alerts.

> ⚠️ **Disclaimer:** For educational and research purposes only. Not financial advice. Crypto trading involves significant risk of capital loss loss loss.

---

## ✨ Features

| Feature | Description |
|---|---|
| 🧠 **5 Built-in Strategies** | EMA Crossover, RSI Mean Reversion, MACD+Volume, BB Breakout, Triple Confirmation |
| 📊 **Interactive Dashboard** | Plotly Dash UI — equity curve, trade log, PnL distribution, price chart with signals |
| 📈 **Full Performance Metrics** | Sharpe, Sortino, Max Drawdown, Win Rate, Profit Factor, CAGR |
| 💾 **CSV Export** | Summary, trade log, equity curve exported automatically |
| 📱 **Telegram Alerts** | Send backtest summaries and trade signals to your Telegram |
| ⚡ **Strategy Comparator** | Compare all strategies side-by-side in one command |
| 🛡️ **Risk Management** | ATR-based sizing, SL/TP, max drawdown circuit breaker |
| 🔁 **Multi-Timeframe** | 1m, 5m, 15m, 1h, 4h, 1d |
| 🪙 **Multi-Asset** | SOL, BTC, ETH, BNB, AVAX + any Binance Futures pair |

---

## 📂 Project Structure

```
crypto-backtest-engine/
├── main.py                     # CLI entry point
├── requirements.txt
├── .gitignore
├── README.md
├── src/
│   ├── config.py               # Settings & constants
│   ├── data.py                 # OHLCV fetch + indicator computation
│   ├── engine.py               # Core backtest engine (bar-by-bar simulation)
│   ├── export.py               # CSV & JSON export + console report
│   └── telegram_alerts.py      # Telegram Bot alert system
├── strategies/
│   └── strategies.py           # 5 built-in strategies + registry
├── dashboard/
│   └── app.py                  # Plotly Dash interactive dashboard
├── results/                    # Auto-generated CSV/JSON output
└── tests/
    └── test_engine.py          # Unit tests (25 tests)
```

---

## 🚀 Quick Start

### 1. Clone & install

```bash
git clone https://github.com/YOUR_USERNAME/crypto-backtest-engine.git
cd crypto-backtest-engine
pip install -r requirements.txt
```

### 2. Run a backtest

```bash
# Default: SOL/USDT 1h, EMA Crossover strategy
python main.py

# BTC 4h with RSI Mean Reversion
python main.py --symbol BTCUSDT --tf 4h --strategy rsi_mean_reversion

# Compare all strategies on ETH 1h
python main.py --symbol ETHUSDT --tf 1h --compare

# List available strategies
python main.py --list-strategies
```

### 3. Launch the dashboard

```bash
python main.py --dashboard
# → Open http://127.0.0.1:8050
```

---

## 📊 Sample Output

```
╔══════════════════════════════════════════════════════════╗
║              BACKTEST RESULTS SUMMARY                   ║
╚══════════════════════════════════════════════════════════╝

  Symbol    : SOLUSDT
  Interval  : 1h
  Strategy  : ema_crossover

┌──────────────── PERFORMANCE ──────────────────────────────
│  🟢 Total Return    : +18.43%
│     Initial Capital : $1,000.00
│     Final Capital   : $1,184.30
│     Net PnL         : +$184.30
└───────────────────────────────────────────────────────────

┌──────────────── RISK METRICS ─────────────────────────────
│  🟡 Max Drawdown    : -9.21%
│  🟢 Sharpe Ratio    : 1.847
│     Sortino Ratio   : 2.103
│  🟢 Profit Factor   : 1.934
└───────────────────────────────────────────────────────────

┌──────────────── TRADE STATS ──────────────────────────────
│  Total Trades       : 47
│  Win Rate           : 55.3%
│  Winners / Losers   : 26 / 21
│  Avg Trade          : +0.392%
│  Best Trade         : +4.821%
│  Worst Trade        : -2.103%
│  Avg Hold (hours)   : 8.4h
└───────────────────────────────────────────────────────────
```

---

## 🧠 Strategies

### 1. EMA Crossover
Signal when EMA9 crosses EMA21. **SL:** 1.5× ATR | **TP:** 3× ATR (2:1 RR)

### 2. RSI Mean Reversion
RSI oversold (<30) + BB lower touch → Long. RSI overbought (>70) + BB upper → Short. Target: BB midline.

### 3. MACD + Volume
MACD histogram sign change + volume spike (>1.5× average). **SL:** 2× ATR | **TP:** 4× ATR

### 4. Bollinger Breakout
Detects BB squeeze (width < 20th percentile) then trades the breakout. **SL:** BB midline.

### 5. Triple Confirmation
RSI + MACD + EMA55 all aligned, triggered by SMA50 price cross. Most selective signal.

---

## ⚙️ Configuration (`src/config.py`)

```python
DEFAULT_INITIAL_CAPITAL = 1000.0    # Starting USD
DEFAULT_COMMISSION = 0.0004         # 0.04% Binance taker fee
DEFAULT_SLIPPAGE = 0.0002           # 0.02% estimated slippage
DEFAULT_RISK_PER_TRADE = 0.01       # 1% of capital per trade
DEFAULT_MAX_DRAWDOWN_LIMIT = 0.20   # Halt engine at 20% drawdown

# Telegram (get from @BotFather)
TELEGRAM_BOT_TOKEN = "YOUR_BOT_TOKEN_HERE"
TELEGRAM_CHAT_ID = "YOUR_CHAT_ID_HERE"
```

---

## 📱 Telegram Setup

1. Create a bot via [@BotFather](https://t.me/botfather) → copy your token
2. Start a conversation with your bot
3. Get your chat ID: `https://api.telegram.org/bot<TOKEN>/getUpdates`
4. Fill in `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` in `src/config.py`
5. Test: `python main.py --telegram-test`

Then send results automatically:
```bash
python main.py --telegram
python main.py --compare --telegram
```

---

## 💾 CSV Export

Results are auto-saved to `/results/` after each run:

| File | Contents |
|---|---|
| `*_summary.csv` | One-row performance summary |
| `*_trades.csv` | Full trade log with entry/exit/PnL |
| `*_equity.csv` | Bar-by-bar equity and drawdown |
| `*_summary.json` | JSON version of summary |

---

## 🧪 Running Tests

```bash
python -m pytest tests/ -v
```

25 tests covering indicators, engine mechanics, strategy signals, and config validation.

---

## 📦 Dependencies

| Package | Use |
|---|---|
| `requests` | Binance API calls |
| `pandas` | Data manipulation |
| `numpy` | Numerical computing |
| `matplotlib` | Static charts |
| `plotly` + `dash` | Interactive dashboard |
| `dash-bootstrap-components` | Dashboard styling |

No API key required — uses **Binance Futures public endpoints** only.

---

## 🗺️ Roadmap

- [ ] Walk-forward optimization
- [ ] Custom strategy plugin system
- [ ] Multi-asset portfolio backtesting
- [ ] Live trading bridge (paper mode)
- [ ] Coinglass liquidation data integration
- [ ] Monte Carlo simulation

---

## 📜 License

MIT License — free to use, modify, and distribute.

---

## 🤝 Contributing

Pull requests welcome. For major changes, open an issue first.

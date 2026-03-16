"""
Telegram Alert System
Sends backtest results and trade notifications via Telegram Bot API.

Setup:
    1. Create a bot via @BotFather on Telegram → get BOT_TOKEN
    2. Start a chat with your bot → get CHAT_ID via getUpdates
    3. Fill in TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID in src/config.py
"""

import requests
from datetime import datetime
from engine import BacktestResult, Trade
from config import Config


class TelegramAlert:
    """Sends formatted messages to a Telegram chat."""

    BASE_URL = "https://api.telegram.org/bot{token}/sendMessage"

    def __init__(
        self,
        token: str = Config.TELEGRAM_BOT_TOKEN,
        chat_id: str = Config.TELEGRAM_CHAT_ID,
    ):
        self.token   = token
        self.chat_id = chat_id
        self._url    = self.BASE_URL.format(token=token)

    def _send(self, text: str, parse_mode: str = "HTML") -> bool:
        """Send a message. Returns True on success."""
        if self.token == "YOUR_BOT_TOKEN_HERE":
            print("[TELEGRAM] Bot token not configured — skipping send.")
            print(f"[TELEGRAM] Would have sent:\n{text}\n")
            return False

        try:
            resp = requests.post(
                self._url,
                json={
                    "chat_id": self.chat_id,
                    "text": text,
                    "parse_mode": parse_mode,
                },
                timeout=10,
            )
            resp.raise_for_status()
            return True
        except requests.RequestException as e:
            print(f"[TELEGRAM] Send failed: {e}")
            return False

    # ── Public Methods ────────────────────────────────────────────────────────

    def send_backtest_summary(self, result: BacktestResult) -> bool:
        """Send a formatted backtest summary."""
        ret_emoji = "📈" if result.total_return_pct > 0 else "📉"
        dd_emoji  = "🔴" if result.max_drawdown_pct > 15 else "🟡"
        pf_emoji  = "✅" if result.profit_factor > 1.5 else "⚠️"

        msg = (
            f"<b>🤖 BACKTEST COMPLETE</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━━\n"
            f"<b>Symbol</b>   : {result.symbol}\n"
            f"<b>Interval</b> : {result.interval}\n"
            f"<b>Strategy</b> : {result.strategy}\n"
            f"━━━━━━━━━━━━━━━━━━━━━\n"
            f"{ret_emoji} <b>Return</b>   : {result.total_return_pct:+.2f}%\n"
            f"   Capital  : ${result.initial_capital:,.0f} → ${result.final_capital:,.2f}\n"
            f"{dd_emoji} <b>Max DD</b>   : -{result.max_drawdown_pct:.2f}%\n"
            f"📊 <b>Sharpe</b>   : {result.sharpe_ratio:.3f}\n"
            f"{pf_emoji} <b>P. Factor</b>: {result.profit_factor:.3f}\n"
            f"━━━━━━━━━━━━━━━━━━━━━\n"
            f"🎯 <b>Trades</b>   : {result.total_trades} | WR: {result.win_rate:.1f}%\n"
            f"   W/L      : {result.winning_trades}/{result.losing_trades}\n"
            f"   Avg      : {result.avg_trade_pct:+.2f}%\n"
            f"   Best     : {result.best_trade_pct:+.2f}%\n"
            f"   Worst    : {result.worst_trade_pct:+.2f}%\n"
            f"━━━━━━━━━━━━━━━━━━━━━\n"
            f"🕐 {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}"
        )
        return self._send(msg)

    def send_trade_alert(self, trade: Trade, capital: float) -> bool:
        """Send alert when a trade is opened."""
        icon = "🟢 LONG" if trade.direction == "long" else "🔴 SHORT"
        msg = (
            f"<b>⚡ NEW TRADE SIGNAL</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━━\n"
            f"{icon}\n"
            f"Entry  : <b>${trade.entry_price:.4f}</b>\n"
            f"SL     : ${trade.stop_loss:.4f}\n"
            f"TP     : ${trade.take_profit:.4f}\n"
            f"Size   : ${trade.size:.2f}\n"
            f"Capital: ${capital:,.2f}\n"
            f"🕐 {trade.entry_time}"
        )
        return self._send(msg)

    def send_trade_close(self, trade: Trade, capital: float) -> bool:
        """Send alert when a trade is closed."""
        pnl_icon = "✅" if trade.pnl > 0 else "❌"
        reason_map = {
            "sl":     "🛑 Stop-Loss Hit",
            "tp":     "🎯 Take-Profit Hit",
            "signal": "🔄 Signal Reversal",
            "eod":    "⏱ End of Data",
            "max_dd": "⚠️ Max Drawdown Halt",
        }
        reason_label = reason_map.get(trade.exit_reason, trade.exit_reason)

        msg = (
            f"<b>{pnl_icon} TRADE CLOSED</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━━\n"
            f"Reason  : {reason_label}\n"
            f"Exit    : <b>${trade.exit_price:.4f}</b>\n"
            f"PnL     : <b>{trade.pnl_pct:+.3f}%</b> (${trade.pnl:+.4f})\n"
            f"Capital : ${capital:,.2f}\n"
            f"🕐 {trade.exit_time}"
        )
        return self._send(msg)

    def send_drawdown_alert(self, drawdown_pct: float, capital: float) -> bool:
        """Send alert when max drawdown limit is hit."""
        msg = (
            f"<b>🚨 MAX DRAWDOWN ALERT</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━━\n"
            f"Drawdown : <b>-{drawdown_pct:.2f}%</b>\n"
            f"Capital  : ${capital:,.2f}\n"
            f"Status   : 🛑 Engine Halted\n"
            f"🕐 {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}"
        )
        return self._send(msg)

    def send_custom(self, text: str) -> bool:
        """Send any custom message."""
        return self._send(text)

    def test_connection(self) -> bool:
        """Verify bot connection with a test message."""
        return self.send_custom(
            "✅ <b>Crypto Backtest Engine</b> — Telegram connection verified!"
        )

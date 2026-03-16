"""
Interactive Dashboard — Plotly Dash
Visualizes backtest results with interactive charts.

Run: python dashboard/app.py
Then open: http://127.0.0.1:8050
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "strategies"))

import json
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots
from dash import Dash, dcc, html, Input, Output, State, callback
import dash_bootstrap_components as dbc

from data import fetch_ohlcv
from engine import BacktestEngine
from export import print_summary, export_results
from strategies import STRATEGIES
from config import Config


# ─── App Init ────────────────────────────────────────────────────────────────

app = Dash(
    __name__,
    external_stylesheets=[dbc.themes.CYBORG],
    title="Crypto Backtest Engine",
)

# ─── Layout ──────────────────────────────────────────────────────────────────

app.layout = dbc.Container([
    dbc.Row([
        dbc.Col([
            html.H2("📊 Crypto Backtest Engine", className="text-light mt-3 mb-0"),
            html.Small("Interactive Strategy Backtesting Dashboard", className="text-muted"),
        ])
    ], className="mb-4"),

    # ── Controls ──
    dbc.Card([
        dbc.CardBody([
            dbc.Row([
                dbc.Col([
                    html.Label("Symbol", className="text-light fw-bold"),
                    dcc.Dropdown(
                        id="symbol-select",
                        options=[{"label": s, "value": s} for s in Config.SYMBOLS],
                        value="SOLUSDT",
                        clearable=False,
                        className="mb-2",
                    ),
                ], md=2),
                dbc.Col([
                    html.Label("Timeframe", className="text-light fw-bold"),
                    dcc.Dropdown(
                        id="interval-select",
                        options=[{"label": t, "value": t} for t in Config.TIMEFRAMES],
                        value="1h",
                        clearable=False,
                        className="mb-2",
                    ),
                ], md=2),
                dbc.Col([
                    html.Label("Strategy", className="text-light fw-bold"),
                    dcc.Dropdown(
                        id="strategy-select",
                        options=[{"label": k.replace("_", " ").title(), "value": k}
                                 for k in STRATEGIES.keys()],
                        value="ema_crossover",
                        clearable=False,
                        className="mb-2",
                    ),
                ], md=3),
                dbc.Col([
                    html.Label("Initial Capital ($)", className="text-light fw-bold"),
                    dbc.Input(id="capital-input", type="number", value=1000,
                              min=100, step=100, className="mb-2"),
                ], md=2),
                dbc.Col([
                    html.Label("Candles", className="text-light fw-bold"),
                    dbc.Input(id="limit-input", type="number", value=500,
                              min=200, max=1500, step=100, className="mb-2"),
                ], md=2),
                dbc.Col([
                    html.Label("\u00a0", className="d-block"),
                    dbc.Button("▶ Run Backtest", id="run-btn", color="success",
                               className="w-100 fw-bold"),
                ], md=1),
            ]),
        ])
    ], className="mb-3 bg-dark border-secondary"),

    # ── KPI Cards ──
    dbc.Row(id="kpi-row", className="mb-3"),

    # ── Charts ──
    dbc.Row([
        dbc.Col([
            dbc.Card([
                dbc.CardHeader("Equity Curve & Drawdown", className="text-light fw-bold"),
                dbc.CardBody([dcc.Graph(id="equity-chart", style={"height": "350px"})]),
            ], className="bg-dark border-secondary"),
        ], md=8),
        dbc.Col([
            dbc.Card([
                dbc.CardHeader("Trade PnL Distribution", className="text-light fw-bold"),
                dbc.CardBody([dcc.Graph(id="pnl-dist-chart", style={"height": "350px"})]),
            ], className="bg-dark border-secondary"),
        ], md=4),
    ], className="mb-3"),

    dbc.Row([
        dbc.Col([
            dbc.Card([
                dbc.CardHeader("Price Chart with Signals", className="text-light fw-bold"),
                dbc.CardBody([dcc.Graph(id="price-chart", style={"height": "400px"})]),
            ], className="bg-dark border-secondary"),
        ]),
    ], className="mb-3"),

    # ── Trade Log ──
    dbc.Card([
        dbc.CardHeader("Trade Log", className="text-light fw-bold"),
        dbc.CardBody([html.Div(id="trade-table")]),
    ], className="bg-dark border-secondary mb-4"),

    # ── Export Button ──
    dbc.Row([
        dbc.Col([
            dbc.Button("💾 Export to CSV", id="export-btn", color="primary", outline=True),
            html.Span(id="export-status", className="text-success ms-3"),
        ])
    ], className="mb-4"),

    dcc.Store(id="result-store"),
], fluid=True, className="bg-dark min-vh-100")


# ─── Callbacks ───────────────────────────────────────────────────────────────

@app.callback(
    Output("result-store", "data"),
    Output("kpi-row", "children"),
    Output("equity-chart", "figure"),
    Output("pnl-dist-chart", "figure"),
    Output("price-chart", "figure"),
    Output("trade-table", "children"),
    Input("run-btn", "n_clicks"),
    State("symbol-select", "value"),
    State("interval-select", "value"),
    State("strategy-select", "value"),
    State("capital-input", "value"),
    State("limit-input", "value"),
    prevent_initial_call=True,
)
def run_backtest(n_clicks, symbol, interval, strategy_name, capital, limit):
    # Fetch data
    df = fetch_ohlcv(symbol=symbol, interval=interval, limit=limit or 500)
    if df.empty:
        return {}, [], go.Figure(), go.Figure(), go.Figure(), "No data available."

    # Run backtest
    engine = BacktestEngine(initial_capital=float(capital or 1000))
    strategy_fn = STRATEGIES[strategy_name]
    result = engine.run(df, strategy_fn, symbol=symbol, interval=interval)
    print_summary(result)

    # Serialize result for store
    store_data = {
        "symbol": result.symbol,
        "interval": result.interval,
        "strategy": result.strategy,
        "initial_capital": result.initial_capital,
        "final_capital": result.final_capital,
        "total_return_pct": result.total_return_pct,
        "max_drawdown_pct": result.max_drawdown_pct,
        "sharpe_ratio": result.sharpe_ratio,
        "sortino_ratio": result.sortino_ratio,
        "win_rate": result.win_rate,
        "profit_factor": result.profit_factor,
        "total_trades": result.total_trades,
        "winning_trades": result.winning_trades,
        "losing_trades": result.losing_trades,
        "avg_trade_pct": result.avg_trade_pct,
        "best_trade_pct": result.best_trade_pct,
        "worst_trade_pct": result.worst_trade_pct,
        "avg_hold_bars": result.avg_hold_bars,
        "equity_curve": result.equity_curve,
        "drawdown_curve": result.drawdown_curve,
        "trades": [
            {
                "entry_time": str(t.entry_time),
                "exit_time": str(t.exit_time),
                "direction": t.direction,
                "entry_price": t.entry_price,
                "exit_price": t.exit_price,
                "pnl": t.pnl,
                "pnl_pct": t.pnl_pct,
                "exit_reason": t.exit_reason,
            }
            for t in result.trades
        ],
    }

    # KPI Cards
    def kpi_card(title, value, color="light"):
        return dbc.Col([
            dbc.Card([
                dbc.CardBody([
                    html.Small(title, className="text-muted"),
                    html.H4(value, className=f"text-{color} mb-0 fw-bold"),
                ])
            ], className="bg-dark border-secondary text-center"),
        ], md=2)

    ret_color = "success" if result.total_return_pct > 0 else "danger"
    kpis = [
        kpi_card("Total Return", f"{result.total_return_pct:+.2f}%", ret_color),
        kpi_card("Max Drawdown", f"-{result.max_drawdown_pct:.2f}%", "danger"),
        kpi_card("Sharpe Ratio", f"{result.sharpe_ratio:.3f}", "info"),
        kpi_card("Win Rate", f"{result.win_rate:.1f}%", "warning"),
        kpi_card("Profit Factor", f"{result.profit_factor:.3f}", "info"),
        kpi_card("Total Trades", str(result.total_trades), "light"),
    ]

    # Equity + Drawdown Chart
    eq_fig = make_subplots(rows=2, cols=1, shared_xaxes=True,
                           row_heights=[0.7, 0.3], vertical_spacing=0.05)
    eq_fig.add_trace(go.Scatter(
        y=result.equity_curve, mode="lines",
        line=dict(color="#26a69a", width=1.5), name="Equity",
        fill="tozeroy", fillcolor="rgba(38,166,154,0.1)",
    ), row=1, col=1)
    eq_fig.add_trace(go.Scatter(
        y=[-d * 100 for d in result.drawdown_curve], mode="lines",
        line=dict(color="#ef5350", width=1), name="Drawdown %",
        fill="tozeroy", fillcolor="rgba(239,83,80,0.15)",
    ), row=2, col=1)
    eq_fig.update_layout(
        paper_bgcolor="#1a1a2e", plot_bgcolor="#0d1117",
        font=dict(color="gray"), showlegend=False, margin=dict(l=10, r=10, t=10, b=10),
    )
    eq_fig.update_xaxes(gridcolor="#1f2937")
    eq_fig.update_yaxes(gridcolor="#1f2937")

    # PnL Distribution
    pnl_pcts = [t.pnl_pct for t in result.trades]
    pnl_colors = ["#26a69a" if p > 0 else "#ef5350" for p in pnl_pcts]
    pnl_fig = go.Figure(go.Bar(
        y=pnl_pcts, marker_color=pnl_colors,
        name="Trade PnL %",
    ))
    pnl_fig.update_layout(
        paper_bgcolor="#1a1a2e", plot_bgcolor="#0d1117",
        font=dict(color="gray"), showlegend=False,
        margin=dict(l=10, r=10, t=10, b=10),
        yaxis=dict(gridcolor="#1f2937", title="%"),
        xaxis=dict(gridcolor="#1f2937", title="Trade #"),
    )

    # Price Chart with signals
    tail = df.tail(200).copy().reset_index(drop=True)
    price_fig = go.Figure()
    price_fig.add_trace(go.Candlestick(
        x=tail["timestamp"], open=tail["open"], high=tail["high"],
        low=tail["low"], close=tail["close"], name="Price",
        increasing_line_color="#26a69a", decreasing_line_color="#ef5350",
    ))
    price_fig.add_trace(go.Scatter(
        x=tail["timestamp"], y=tail["ema_21"],
        line=dict(color="#ffd54f", width=1), name="EMA 21",
    ))
    price_fig.add_trace(go.Scatter(
        x=tail["timestamp"], y=tail["bb_upper"],
        line=dict(color="#90caf9", width=0.8, dash="dot"), name="BB Upper",
    ))
    price_fig.add_trace(go.Scatter(
        x=tail["timestamp"], y=tail["bb_lower"],
        line=dict(color="#90caf9", width=0.8, dash="dot"), name="BB Lower",
        fill="tonexty", fillcolor="rgba(144,202,249,0.05)",
    ))

    # Plot trade entries/exits on chart
    for t in result.trades[-50:]:
        icon = "▲" if t.direction == "long" else "▼"
        color = "#26a69a" if t.direction == "long" else "#ef5350"
        price_fig.add_annotation(
            x=t.entry_time, y=t.entry_price,
            text=icon, showarrow=False,
            font=dict(color=color, size=12),
        )

    price_fig.update_layout(
        paper_bgcolor="#1a1a2e", plot_bgcolor="#0d1117",
        font=dict(color="gray"), showlegend=True,
        legend=dict(bgcolor="rgba(0,0,0,0.3)", font=dict(size=10)),
        margin=dict(l=10, r=10, t=10, b=10),
        xaxis=dict(gridcolor="#1f2937", rangeslider=dict(visible=False)),
        yaxis=dict(gridcolor="#1f2937"),
    )

    # Trade table
    if result.trades:
        rows = []
        for t in result.trades[-20:]:
            pnl_color = "success" if t.pnl > 0 else "danger"
            rows.append(html.Tr([
                html.Td(str(t.entry_time)[:16], className="text-muted small"),
                html.Td(str(t.exit_time)[:16] if t.exit_time else "-", className="text-muted small"),
                html.Td(t.direction.upper(), className=f"text-{'success' if t.direction=='long' else 'danger'} fw-bold small"),
                html.Td(f"${t.entry_price:.4f}", className="text-light small"),
                html.Td(f"${t.exit_price:.4f}" if t.exit_price else "-", className="text-light small"),
                html.Td(f"{t.pnl_pct:+.3f}%", className=f"text-{pnl_color} fw-bold small"),
                html.Td(t.exit_reason or "-", className="text-muted small"),
            ]))
        table = dbc.Table([
            html.Thead(html.Tr([
                html.Th("Entry"), html.Th("Exit"), html.Th("Dir"),
                html.Th("Entry $"), html.Th("Exit $"), html.Th("PnL %"), html.Th("Reason"),
            ], className="text-muted")),
            html.Tbody(rows),
        ], dark=True, striped=True, hover=True, size="sm", className="mb-0")
    else:
        table = html.P("No trades generated.", className="text-muted")

    return store_data, kpis, eq_fig, pnl_fig, price_fig, table


@app.callback(
    Output("export-status", "children"),
    Input("export-btn", "n_clicks"),
    State("result-store", "data"),
    prevent_initial_call=True,
)
def export_csv(n_clicks, data):
    if not data:
        return "Run a backtest first."
    os.makedirs(Config.RESULTS_DIR, exist_ok=True)
    ts = __import__("datetime").datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    path = os.path.join(Config.RESULTS_DIR, f"{data['symbol']}_{data['strategy']}_{ts}_dashboard_export.csv")
    rows = data.get("trades", [])
    if rows:
        pd.DataFrame(rows).to_csv(path, index=False)
        return f"✅ Exported → {path}"
    return "No trades to export."


if __name__ == "__main__":
    print(f"\n[DASHBOARD] Starting at http://{Config.DASHBOARD_HOST}:{Config.DASHBOARD_PORT}")
    app.run(debug=True, host=Config.DASHBOARD_HOST, port=Config.DASHBOARD_PORT)

# NSE Swing Bot — Indian Stock Market Swing Trading Dashboard

Standalone full-stack dark-mode swing trading bot & dashboard built for **1-to-7 day NSE equity trades targeting 3%–6% upside**, combining `yfinance` + `pandas-ta` technicals, Moneycontrol & Economic Times RSS + web search catalysts, a **Gemini-powered Verification Agent**, and a **Nifty 50 trend filter guardrail**.

## Architecture

- **Backend (`backend/`)**: Python + FastAPI
  - `app/services/market_data.py` — Fetches `.NS` OHLCV data via `yfinance`, computes **20 EMA**, **50 EMA**, **RSI(14)**, **ATR(14)**, and **Relative Volume (RVOL)** via `pandas-ta`, screens 35 liquid NSE leaders, and tracks the **Nifty 50 (`^NSEI`) trend filter**.
  - `app/services/news_fetcher.py` — Aggregates recent market news & brokerage calls from **Moneycontrol RSS**, **Economic Times RSS** (including Brokerage Recommendations), **Google News India**, and **DuckDuckGo Web Search**.
  - `app/services/gemini_agent.py` — **Gemini Verification Agent** (`google-genai`) that cross-checks news sentiment against technical alignment and Nifty 50 market strength to compute validated **Entry**, **Stop-Loss invalidation**, and **Target (3%–6% upside)** levels (with a deterministic quantitative fallback if `GEMINI_API_KEY` is not set).
- **Frontend (`frontend/`)**: React + Vite + Tailwind CSS + Recharts
  - **Persistent Nifty 50 Trend Filter Banner**: Flags all swing picks when the broader market is weak.
  - **Tab 1 — Top Swing Picks**: Validated candidates with confidence gauges, alignment badges, catalysts, sparklines, risk-reward ladders, and dedicated **Stop-Loss Invalidation** boxes on every card.
  - **Tab 2 — Stock Analyzer**: Search any NSE symbol (e.g., `RELIANCE`, `HAL`, `TRENT`, `TATAMOTORS`) for a **1-week movement outlook (`BUY` / `HOLD` / `SELL`)**, interactive 60-day Price + 20/50 EMA + Stop-Loss/Target chart, technicals, basic financials, and recent news & brokerage calls.

## Quick Start

### 1. Optional: Enable Gemini AI Verification
```bash
cp /Users/sahiltonse/nse-swing-bot/backend/.env.example /Users/sahiltonse/nse-swing-bot/backend/.env
# Add GEMINI_API_KEY=your_key_here inside backend/.env
```

### 2. Start Backend (port 8000)
```bash
cd /Users/sahiltonse/nse-swing-bot/backend
.venv/bin/uvicorn app.main:app --reload --port 8000
```

### 3. Start Frontend (port 5173)
```bash
cd /Users/sahiltonse/nse-swing-bot/frontend
npm run dev
```

Open `http://localhost:5173`.

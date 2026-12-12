# NSE Swing Bot — Workspace Guidelines

This is a standalone full-stack Indian Stock Market Swing Trading Dashboard (**NSE Swing Pulse**) targeting **1-to-7 day NSE equity trades with 3%–6% profit potential**.

## Project Layout
- `backend/` — FastAPI + `yfinance` (`.NS`) + `pandas-ta-classic` + Moneycontrol/Economic Times RSS & Web Search + Gemini Verification Agent (`google-genai`).
- `frontend/` — React + Vite + Tailwind CSS dark-mode dashboard (`Top Swing Picks` & `Stock Analyzer`).

## Core Guardrails
1. **Nifty 50 Trend Filter (`^NSEI`)**: Always evaluate broader market trend (20/50 EMA & RSI(14)). Whenever Nifty 50 is weak (`is_weak=true`), explicitly flag all long swing candidates and apply conservative confidence/risk sizing.
2. **Strict Swing Risk-Reward**:
   - Target upside for 1–7 day swing setups is strictly calibrated within **3.0%–6.0%**.
   - Every trade card and stock analysis view must display an explicit **Stop-Loss Invalidation Level** anchored to ATR(14) / recent swing support.
3. **Python Environment**: Always use `backend/.venv/bin/python` and `backend/.venv/bin/pip` — never install packages globally.
4. **Secrets Safety**: Keep `GEMINI_API_KEY` exclusively in `backend/.env` (gitignored); never commit API keys.

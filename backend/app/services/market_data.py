from __future__ import annotations

import logging
import threading
from datetime import datetime, timezone
from typing import Optional

import numpy as np
import pandas as pd
try:
    import pandas_ta as ta
except ImportError:
    import pandas_ta_classic as ta
import yfinance as yf
from cachetools import TTLCache

from app.config import NSE_SWING_UNIVERSE, settings
from app.models import (
    BasicFinancials,
    NiftyMarketRegime,
    PricePoint,
    TechnicalIndicators,
)

logger = logging.getLogger(__name__)

_nifty_cache: TTLCache = TTLCache(maxsize=2, ttl=settings.MARKET_CACHE_TTL)
_stock_cache: TTLCache = TTLCache(maxsize=128, ttl=settings.MARKET_CACHE_TTL)
_financials_cache: TTLCache = TTLCache(maxsize=128, ttl=900)
_yf_download_lock = threading.Lock()


def _safe_yf_download(*args, **kwargs) -> pd.DataFrame:
    """Serialize yf.download calls to prevent yfinance SQLite tz-cache lock contention."""
    with _yf_download_lock:
        return yf.download(*args, **kwargs)


def normalize_nse_symbol(raw_symbol: str) -> tuple[str, str]:
    """Return (clean_symbol_without_suffix, yahoo_ticker_with_NS)."""
    cleaned = raw_symbol.strip().upper().replace(" ", "")
    if cleaned.endswith(".NS"):
        base = cleaned[:-3]
        return base, cleaned
    if cleaned.endswith(".BO"):
        base = cleaned[:-3]
        return base, cleaned
    return cleaned, f"{cleaned}.NS"


def _extract_ohlcv_df(df: pd.DataFrame, ticker: Optional[str] = None) -> pd.DataFrame:
    """Normalize yfinance DataFrame (single or MultiIndex) into standard OHLCV columns."""
    if df is None or df.empty:
        return pd.DataFrame()

    out = df.copy()
    if isinstance(out.columns, pd.MultiIndex):
        if ticker and ticker in out.columns.get_level_values(0):
            out = out[ticker].copy()
        elif ticker and ticker in out.columns.get_level_values(-1):
            out = out.xs(ticker, axis=1, level=-1).copy()
        else:
            # Flatten first matching OHLCV level
            out.columns = [col[0] if isinstance(col, tuple) else col for col in out.columns]

    required = ["Open", "High", "Low", "Close", "Volume"]
    missing = [c for c in required if c not in out.columns]
    if missing:
        return pd.DataFrame()

    out = out[required].dropna(subset=["Close", "High", "Low", "Open"]).copy()
    for col in ["Open", "High", "Low", "Close", "Volume"]:
        out[col] = pd.to_numeric(out[col], errors="coerce")
    out = out.dropna(subset=["Close"]).copy()
    out["Volume"] = out["Volume"].fillna(0)
    return out


def compute_indicators(df: pd.DataFrame) -> tuple[pd.DataFrame, TechnicalIndicators]:
    """Compute 20/50 EMA, RSI(14), ATR(14), and Relative Volume using pandas-ta."""
    if df.empty or len(df) < 25:
        raise ValueError("Insufficient historical OHLCV bars to compute technical indicators.")

    data = df.copy()
    data["EMA20"] = ta.ema(data["Close"], length=20)
    data["EMA50"] = ta.ema(data["Close"], length=50)
    data["RSI14"] = ta.rsi(data["Close"], length=14)
    data["ATR14"] = ta.atr(data["High"], data["Low"], data["Close"], length=14)
    data["VOL_SMA20"] = data["Volume"].rolling(window=20, min_periods=5).mean()

    latest = data.iloc[-1]
    prev = data.iloc[-2]

    last_price = float(latest["Close"])
    prev_close = float(prev["Close"])
    change_pct = ((last_price - prev_close) / prev_close) * 100.0 if prev_close else 0.0

    idx_5d = max(0, len(data) - 6)
    idx_20d = max(0, len(data) - 21)
    close_5d = float(data.iloc[idx_5d]["Close"])
    close_20d = float(data.iloc[idx_20d]["Close"])
    five_day_ret = ((last_price - close_5d) / close_5d) * 100.0 if close_5d else 0.0
    twenty_day_ret = ((last_price - close_20d) / close_20d) * 100.0 if close_20d else 0.0

    ema20 = float(latest["EMA20"]) if pd.notna(latest["EMA20"]) else last_price
    ema50 = float(latest["EMA50"]) if pd.notna(latest["EMA50"]) else ema20
    rsi14 = float(latest["RSI14"]) if pd.notna(latest["RSI14"]) else 50.0
    atr14 = float(latest["ATR14"]) if pd.notna(latest["ATR14"]) else last_price * 0.02
    atr_pct = (atr14 / last_price) * 100.0 if last_price else 2.0

    latest_vol = int(latest["Volume"]) if pd.notna(latest["Volume"]) else 0
    avg_vol_20d = int(latest["VOL_SMA20"]) if pd.notna(latest["VOL_SMA20"]) and latest["VOL_SMA20"] > 0 else max(latest_vol, 1)
    # If intraday latest volume is near zero (e.g. market open/holiday bar), use previous completed session volume for RVOL
    rvol_vol = latest_vol if latest_vol > 0 else int(prev["Volume"])
    relative_volume = round(rvol_vol / avg_vol_20d, 2) if avg_vol_20d > 0 else 1.0

    price_vs_ema20_pct = ((last_price - ema20) / ema20) * 100.0 if ema20 else 0.0
    price_vs_ema50_pct = ((last_price - ema50) / ema50) * 100.0 if ema50 else 0.0

    if last_price > ema20 and ema20 > ema50:
        ema_trend = "BULLISH_STACK"
    elif last_price > ema20 and ema20 <= ema50:
        ema_trend = "RECOVERY"
    elif last_price < ema20 and ema20 < ema50:
        ema_trend = "BEARISH_STACK"
    else:
        ema_trend = "CONSOLIDATION"

    if rsi14 < 35:
        rsi_zone = "OVERSOLD"
    elif rsi14 < 50:
        rsi_zone = "NEUTRAL"
    elif rsi14 <= 70:
        rsi_zone = "BULLISH_MOMENTUM"
    else:
        rsi_zone = "OVERBOUGHT"

    recent_window = data.tail(10)
    recent_swing_low = float(recent_window["Low"].min())
    recent_swing_high = float(recent_window["High"].max())

    # Swing Setup Quality Score (0-100) tailored for 1-7 day 3-6% momentum/pullback swings
    score = 45.0
    if ema_trend == "BULLISH_STACK":
        score += 22.0
    elif ema_trend == "RECOVERY":
        score += 12.0
    elif ema_trend == "CONSOLIDATION":
        score += 2.0
    else:
        score -= 18.0

    # Ideal RSI sweet spot for 1-7 day continuation without extreme overextension
    if 52 <= rsi14 <= 66:
        score += 16.0
    elif 45 <= rsi14 < 52 or 66 < rsi14 <= 72:
        score += 8.0
    elif 34 <= rsi14 < 45:
        score += 2.0  # potential mean-reversion bounce
    elif rsi14 > 76:
        score -= 12.0  # overheated risk

    # Relative Volume confirmation
    if relative_volume >= 1.5:
        score += 12.0
    elif relative_volume >= 1.15:
        score += 7.0
    elif relative_volume < 0.7:
        score -= 5.0

    # Pullback / proximity to 20 EMA (not chased too far above EMA20)
    if -1.0 <= price_vs_ema20_pct <= 4.0:
        score += 8.0
    elif 4.0 < price_vs_ema20_pct <= 7.0:
        score += 3.0
    elif price_vs_ema20_pct > 8.5:
        score -= 8.0

    # Volatility sweet spot for 3-6% swing in 1-7 days (1.3% - 3.8% daily ATR)
    if 1.3 <= atr_pct <= 3.8:
        score += 5.0
    elif atr_pct > 5.5:
        score -= 6.0

    # Positive short-term momentum bias
    if 0.5 <= five_day_ret <= 8.0:
        score += 4.0
    elif five_day_ret < -6.0:
        score -= 6.0

    setup_score = round(float(np.clip(score, 5.0, 98.0)), 1)

    indicators = TechnicalIndicators(
        last_price=round(last_price, 2),
        prev_close=round(prev_close, 2),
        change_pct=round(change_pct, 2),
        five_day_return_pct=round(five_day_ret, 2),
        twenty_day_return_pct=round(twenty_day_ret, 2),
        ema20=round(ema20, 2),
        ema50=round(ema50, 2),
        ema_trend=ema_trend,
        price_vs_ema20_pct=round(price_vs_ema20_pct, 2),
        price_vs_ema50_pct=round(price_vs_ema50_pct, 2),
        rsi14=round(rsi14, 1),
        rsi_zone=rsi_zone,
        atr14=round(atr14, 2),
        atr_pct=round(atr_pct, 2),
        volume=latest_vol,
        avg_volume_20d=avg_vol_20d,
        relative_volume=round(relative_volume, 2),
        recent_swing_low=round(recent_swing_low, 2),
        recent_swing_high=round(recent_swing_high, 2),
        setup_score=setup_score,
    )
    return data, indicators


def _df_to_price_points(df: pd.DataFrame, tail_n: int = 60) -> list[PricePoint]:
    points: list[PricePoint] = []
    subset = df.tail(tail_n)
    for idx, row in subset.iterrows():
        date_str = idx.strftime("%Y-%m-%d") if hasattr(idx, "strftime") else str(idx)[:10]
        points.append(
            PricePoint(
                date=date_str,
                open=round(float(row["Open"]), 2),
                high=round(float(row["High"]), 2),
                low=round(float(row["Low"]), 2),
                close=round(float(row["Close"]), 2),
                volume=int(row["Volume"]) if pd.notna(row["Volume"]) else 0,
                ema20=round(float(row["EMA20"]), 2) if "EMA20" in row and pd.notna(row["EMA20"]) else None,
                ema50=round(float(row["EMA50"]), 2) if "EMA50" in row and pd.notna(row["EMA50"]) else None,
            )
        )
    return points


def get_nifty_regime(force_refresh: bool = False) -> NiftyMarketRegime:
    """Fetch Nifty 50 (^NSEI) and compute broader market trend filter guardrail."""
    if not force_refresh and "nifty" in _nifty_cache:
        return _nifty_cache["nifty"]

    raw = _safe_yf_download("^NSEI", period="6mo", interval="1d", progress=False, auto_adjust=False)
    df = _extract_ohlcv_df(raw, "^NSEI")
    if df.empty or len(df) < 25:
        raise RuntimeError("Unable to fetch Nifty 50 (^NSEI) data from Yahoo Finance.")

    enriched, ind = compute_indicators(df)

    # Nifty 50 Guardrail Logic
    if ind.last_price > ind.ema20 and ind.ema20 > ind.ema50 and ind.rsi14 >= 50:
        regime = "BULLISH"
        is_weak = False
        trend_summary = (
            f"Nifty 50 is in a healthy uptrend above both 20 EMA ({ind.ema20:,.1f}) and "
            f"50 EMA ({ind.ema50:,.1f}) with RSI(14) at {ind.rsi14:.1f}."
        )
        guardrail_message = "Broad market trend supports long 1–7 day swing setups with standard risk sizing."
    elif (ind.last_price < ind.ema20 and ind.last_price < ind.ema50) or (
        ind.last_price < ind.ema20 and ind.rsi14 < 48
    ) or (ind.ema20 < ind.ema50 and ind.rsi14 < 50):
        regime = "WEAK"
        is_weak = True
        trend_summary = (
            f"Nifty 50 is showing structural weakness (Close {ind.last_price:,.1f} vs 20 EMA {ind.ema20:,.1f}, "
            f"50 EMA {ind.ema50:,.1f}, RSI {ind.rsi14:.1f})."
        )
        guardrail_message = (
            "WEAK MARKET GUARDRAIL ACTIVE: Nifty 50 trend is weak. All long swing picks are flagged; "
            "cut position size by 50%, tighten stops, or wait for Nifty to reclaim its 20 EMA."
        )
    else:
        regime = "NEUTRAL"
        is_weak = False
        trend_summary = (
            f"Nifty 50 is consolidating near moving averages (20 EMA {ind.ema20:,.1f}, "
            f"50 EMA {ind.ema50:,.1f}, RSI {ind.rsi14:.1f})."
        )
        guardrail_message = "Market is range-bound. Be selective and prioritize high relative-volume catalysts."

    result = NiftyMarketRegime(
        last_price=ind.last_price,
        change_pct=ind.change_pct,
        five_day_change_pct=ind.five_day_return_pct,
        ema20=ind.ema20,
        ema50=ind.ema50,
        rsi14=ind.rsi14,
        regime=regime,
        is_weak=is_weak,
        trend_summary=trend_summary,
        guardrail_message=guardrail_message,
        updated_at=datetime.now(timezone.utc).isoformat(),
        history=_df_to_price_points(enriched, tail_n=35),
    )
    _nifty_cache["nifty"] = result
    return result


def fetch_stock_technicals(raw_symbol: str, force_refresh: bool = False) -> tuple[str, str, TechnicalIndicators, list[PricePoint]]:
    """Fetch 6-month OHLCV for any NSE stock and return technicals + 60-day history."""
    base_symbol, ticker = normalize_nse_symbol(raw_symbol)
    cache_key = f"tech:{ticker}"
    if not force_refresh and cache_key in _stock_cache:
        return _stock_cache[cache_key]

    raw = _safe_yf_download(ticker, period="6mo", interval="1d", progress=False, auto_adjust=False)
    df = _extract_ohlcv_df(raw, ticker)
    if df.empty or len(df) < 25:
        raise ValueError(f"Could not find sufficient NSE price history for '{ticker}'. Check the NSE symbol.")

    enriched, indicators = compute_indicators(df)
    history = _df_to_price_points(enriched, tail_n=65)
    result = (base_symbol, ticker, indicators, history)
    _stock_cache[cache_key] = result
    return result


def fetch_basic_financials(raw_symbol: str) -> BasicFinancials:
    """Fetch basic fundamental metrics for an NSE ticker via yfinance."""
    base_symbol, ticker = normalize_nse_symbol(raw_symbol)
    if ticker in _financials_cache:
        return _financials_cache[ticker]

    meta = NSE_SWING_UNIVERSE.get(base_symbol, {})
    fallback_name = str(meta.get("name", base_symbol))
    fallback_sector = str(meta.get("sector", "N/A"))

    info: dict = {}
    try:
        t = yf.Ticker(ticker)
        info = t.info or {}
    except Exception as exc:
        logger.warning("Failed to fetch yfinance .info for %s: %s", ticker, exc)

    def _safe_float(val, mult: float = 1.0, decimals: int = 2) -> Optional[float]:
        if val is None or (isinstance(val, float) and np.isnan(val)):
            return None
        try:
            return round(float(val) * mult, decimals)
        except (TypeError, ValueError):
            return None

    mcap_raw = info.get("marketCap")
    market_cap_cr = round(float(mcap_raw) / 1e7, 1) if isinstance(mcap_raw, (int, float)) and mcap_raw > 0 else None

    div_raw = info.get("dividendYield")
    # yfinance dividendYield can be either 0.015 (1.5%) or 1.5 depending on version
    div_yield = None
    if isinstance(div_raw, (int, float)) and not np.isnan(div_raw):
        div_yield = round(div_raw * 100.0, 2) if div_raw < 0.25 else round(div_raw, 2)

    fin = BasicFinancials(
        company_name=info.get("longName") or info.get("shortName") or fallback_name,
        sector=info.get("sector") or fallback_sector,
        industry=info.get("industry") or "N/A",
        market_cap_cr=market_cap_cr,
        trailing_pe=_safe_float(info.get("trailingPE")),
        forward_pe=_safe_float(info.get("forwardPE")),
        price_to_book=_safe_float(info.get("priceToBook")),
        roe_pct=_safe_float(info.get("returnOnEquity"), mult=100.0),
        profit_margin_pct=_safe_float(info.get("profitMargins"), mult=100.0),
        revenue_growth_pct=_safe_float(info.get("revenueGrowth"), mult=100.0),
        debt_to_equity=_safe_float(info.get("debtToEquity")),
        dividend_yield_pct=div_yield,
        week52_high=_safe_float(info.get("fiftyTwoWeekHigh")),
        week52_low=_safe_float(info.get("fiftyTwoWeekLow")),
        book_value=_safe_float(info.get("bookValue")),
    )
    _financials_cache[ticker] = fin
    return fin


def screen_swing_universe(top_n: int = 8) -> tuple[list[dict], int]:
    """Batch-download OHLCV for the curated NSE universe and pre-screen top swing setups."""
    symbols = list(NSE_SWING_UNIVERSE.keys())
    tickers = [f"{s}.NS" for s in symbols]

    raw = _safe_yf_download(
        tickers=tickers,
        period="6mo",
        interval="1d",
        group_by="ticker",
        threads=True,
        progress=False,
        auto_adjust=False,
    )

    candidates: list[dict] = []
    scanned = 0

    for base_sym, ticker in zip(symbols, tickers):
        try:
            df = _extract_ohlcv_df(raw, ticker)
            if df.empty or len(df) < 30:
                continue
            scanned += 1
            enriched, indicators = compute_indicators(df)
            meta = NSE_SWING_UNIVERSE[base_sym]
            candidates.append(
                {
                    "symbol": base_sym,
                    "ticker": ticker,
                    "company_name": str(meta["name"]),
                    "sector": str(meta["sector"]),
                    "aliases": list(meta["aliases"]),
                    "technicals": indicators,
                    "sparkline": _df_to_price_points(enriched, tail_n=25),
                }
            )
        except Exception as exc:
            logger.debug("Skipping %s during universe screen: %s", ticker, exc)
            continue

    # Sort primarily by technical swing setup_score, then relative_volume
    candidates.sort(
        key=lambda item: (item["technicals"].setup_score, item["technicals"].relative_volume),
        reverse=True,
    )
    return candidates[:top_n], scanned

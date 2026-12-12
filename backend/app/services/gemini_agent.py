from __future__ import annotations

import json
import logging
from typing import Optional

from google import genai
from google.genai import types

from app.config import settings
from app.models import (
    BasicFinancials,
    NewsItem,
    NiftyMarketRegime,
    TechnicalIndicators,
    TradePlan,
    VerificationResult,
)

logger = logging.getLogger(__name__)


def is_gemini_configured() -> bool:
    return bool(settings.GEMINI_API_KEY and len(settings.GEMINI_API_KEY) > 10)


def _compute_baseline_levels(
    technicals: TechnicalIndicators,
    outlook: str,
    market_regime: NiftyMarketRegime,
    suggested_entry: Optional[float] = None,
    suggested_sl: Optional[float] = None,
    suggested_target: Optional[float] = None,
    invalidation_hint: Optional[str] = None,
) -> TradePlan:
    """
    Compute and strictly validate Entry, Stop-Loss invalidation level, and Target (3%-6% upside
    for swing long setups) anchored to live LTP, ATR(14), and recent swing structure.
    """
    ltp = technicals.last_price
    atr = max(technicals.atr14, ltp * 0.012)

    # Entry stays tightly anchored around current LTP (within +/-1.2%)
    entry = suggested_entry if (suggested_entry and abs(suggested_entry - ltp) / ltp <= 0.015) else ltp
    entry = round(entry, 2)

    if outlook == "SELL":
        # Protective short / exit invalidation above entry
        default_sl = round(min(entry + max(1.35 * atr, entry * 0.022), entry * 1.045), 2)
        sl = suggested_sl if (suggested_sl and entry * 1.012 <= suggested_sl <= entry * 1.05) else default_sl
        # 3% to 6% downside target
        raw_down_pct = min(6.0, max(3.0, round(technicals.atr_pct * 2.0, 2)))
        default_target = round(entry * (1.0 - raw_down_pct / 100.0), 2)
        if suggested_target and entry * 0.94 <= suggested_target <= entry * 0.97:
            target = round(suggested_target, 2)
        else:
            target = default_target

        upside_pct = round(((entry - target) / entry) * 100.0, 2)
        risk_pct = round(((sl - entry) / entry) * 100.0, 2)
        rr = round(upside_pct / risk_pct, 2) if risk_pct > 0 else 1.5
        invalidation = invalidation_hint or (
            f"Bearish thesis invalidated on daily close above ₹{sl:,.2f} (+{risk_pct:.2f}%, ~1.35× ATR above entry)."
        )
        return TradePlan(
            action="SELL",
            entry_price=entry,
            stop_loss=round(sl, 2),
            target_price=round(target, 2),
            expected_upside_pct=upside_pct,
            stop_loss_risk_pct=risk_pct,
            risk_reward_ratio=rr,
            holding_horizon="2–7 trading days",
            stop_loss_invalidation=invalidation,
        )

    # BUY or HOLD: compute bullish swing risk-reward with strict 3%-6% upside target
    # Stop-loss: tighter of structural swing low buffer or 1.25-1.5x ATR, clamped to [1.5%, 3.8%] below entry
    atr_sl = entry - (1.3 * atr)
    swing_sl = technicals.recent_swing_low * 0.995
    structural_sl = max(atr_sl, swing_sl) if swing_sl < entry * 0.985 else atr_sl
    min_sl = entry * 0.962  # max 3.8% risk
    max_sl = entry * 0.985  # min 1.5% breathing room
    default_sl = round(min(max_sl, max(min_sl, structural_sl)), 2)

    if suggested_sl and min_sl <= suggested_sl <= max_sl:
        sl = round(suggested_sl, 2)
    else:
        sl = default_sl

    # Target: strictly within 3.0% to 6.0% upside for 1-to-7 day swing trades
    # Scale target within 3%-6% based on ATR and market regime (more conservative if Nifty weak)
    if market_regime.is_weak:
        ideal_upside = min(4.8, max(3.2, technicals.atr_pct * 1.7))
    else:
        ideal_upside = min(5.9, max(3.5, technicals.atr_pct * 2.1))
    default_target = round(entry * (1.0 + ideal_upside / 100.0), 2)

    min_target = entry * 1.03
    max_target = entry * 1.06
    if suggested_target and min_target <= suggested_target <= max_target:
        target = round(suggested_target, 2)
    else:
        target = round(min(max_target, max(min_target, default_target)), 2)

    upside_pct = round(((target - entry) / entry) * 100.0, 2)
    risk_pct = round(((entry - sl) / entry) * 100.0, 2)
    rr = round(upside_pct / risk_pct, 2) if risk_pct > 0 else 1.8

    ema_ref = f"20 EMA (₹{technicals.ema20:,.2f})" if sl <= technicals.ema20 else f"recent support (₹{technicals.recent_swing_low:,.2f})"
    invalidation = invalidation_hint or (
        f"Setup invalidated if price closes below ₹{sl:,.2f} (-{risk_pct:.2f}% risk, below {ema_ref} / ~1.3× ATR buffer)."
    )

    return TradePlan(
        action="BUY" if outlook == "BUY" else "HOLD",
        entry_price=entry,
        stop_loss=sl,
        target_price=target,
        expected_upside_pct=upside_pct,
        stop_loss_risk_pct=risk_pct,
        risk_reward_ratio=rr,
        holding_horizon="1–7 trading days",
        stop_loss_invalidation=invalidation,
    )


def _deterministic_verify(
    symbol: str,
    company_name: str,
    technicals: TechnicalIndicators,
    news: list[NewsItem],
    market_regime: NiftyMarketRegime,
    mode: str = "analyzer",
    engine_label: str = "Quantitative Fallback (Set GEMINI_API_KEY for Gemini AI)",
) -> VerificationResult:
    """Transparent rule-based news-vs-technicals cross-checker used when Gemini key is absent or fails."""
    bull_news = sum(1 for n in news if n.sentiment_hint == "BULLISH")
    bear_news = sum(1 for n in news if n.sentiment_hint == "BEARISH")
    broker_calls = [n for n in news if n.category == "brokerage_call"]

    if bull_news > bear_news:
        news_sentiment = "BULLISH"
    elif bear_news > bull_news:
        news_sentiment = "BEARISH"
    else:
        news_sentiment = "NEUTRAL"

    tech_bullish = technicals.ema_trend in ("BULLISH_STACK", "RECOVERY") and 46 <= technicals.rsi14 <= 72
    tech_bearish = technicals.ema_trend == "BEARISH_STACK" or technicals.rsi14 < 40

    if (news_sentiment == "BULLISH" and tech_bullish) or (news_sentiment == "BEARISH" and tech_bearish):
        alignment = "ALIGNED"
    elif (news_sentiment == "BULLISH" and tech_bearish) or (news_sentiment == "BEARISH" and tech_bullish):
        alignment = "DIVERGENT"
    else:
        alignment = "MIXED"

    # Determine 1-week outlook
    if mode == "swing_pick":
        if tech_bearish and news_sentiment == "BEARISH":
            outlook = "HOLD"
        elif technicals.setup_score >= 60 and news_sentiment != "BEARISH":
            outlook = "BUY"
        else:
            outlook = "HOLD"
    else:
        if tech_bullish and news_sentiment != "BEARISH" and technicals.setup_score >= 62:
            outlook = "BUY"
        elif tech_bearish and (news_sentiment == "BEARISH" or technicals.setup_score < 42):
            outlook = "SELL"
        else:
            outlook = "HOLD"

    # Confidence calculation
    conf = int(round(technicals.setup_score))
    if alignment == "ALIGNED":
        conf += 10
    elif alignment == "DIVERGENT":
        conf -= 15
    if broker_calls and news_sentiment == "BULLISH":
        conf += 5
    if market_regime.is_weak and outlook == "BUY":
        conf = min(conf - 10, 74)
    confidence = max(25, min(95, conf))

    trade_plan = _compute_baseline_levels(technicals, outlook, market_regime)

    catalysts: list[str] = []
    for item in news[:3]:
        prefix = f"[{item.broker_name or 'Brokerage'}] " if item.category == "brokerage_call" else ""
        catalysts.append(f"{prefix}{item.title}")
    if technicals.ema_trend == "BULLISH_STACK":
        catalysts.append(
            f"Bullish EMA stack: LTP ₹{technicals.last_price:,.2f} above 20 EMA (₹{technicals.ema20:,.2f}) & 50 EMA (₹{technicals.ema50:,.2f})"
        )
    if technicals.relative_volume >= 1.2:
        catalysts.append(f"Relative volume surge at {technicals.relative_volume:.2f}× 20-day average")
    if not catalysts:
        catalysts.append(f"Technical momentum setup with RSI(14) at {technicals.rsi14:.1f} and ATR {technicals.atr_pct:.2f}%")

    risks: list[str] = []
    if market_regime.is_weak:
        risks.append(f"Nifty 50 weak-market guardrail active (Nifty RSI {market_regime.rsi14:.1f})")
    if technicals.rsi14 > 70:
        risks.append(f"RSI(14) at {technicals.rsi14:.1f} indicates short-term overbought pullback risk")
    if technicals.relative_volume < 0.85:
        risks.append(f"Below-average volume ({technicals.relative_volume:.2f}× RVOL) needs breakout participation")
    if alignment == "DIVERGENT":
        risks.append("News tone diverges from price/EMA technical structure")
    if not risks:
        risks.append(f"Strict stop-loss discipline required below ₹{trade_plan.stop_loss:,.2f} ({trade_plan.stop_loss_risk_pct:.2f}% risk)")

    summary = (
        f"{company_name} ({symbol}) shows a {technicals.ema_trend.replace('_', ' ').lower()} setup "
        f"(RSI {technicals.rsi14:.1f}, RVOL {technicals.relative_volume:.2f}×, ATR {technicals.atr_pct:.2f}%) "
        f"paired with {news_sentiment.lower()} recent headlines ({len(news)} articles, {len(broker_calls)} brokerage mentions). "
        f"Cross-check alignment is {alignment}, supporting a {outlook} 1-week stance targeting "
        f"+{trade_plan.expected_upside_pct:.2f}% with invalidation at ₹{trade_plan.stop_loss:,.2f}."
    )

    flagged = market_regime.is_weak
    market_warning = (
        f"FLAGGED: Broader Nifty 50 tape is WEAK ({market_regime.last_price:,.1f}, RSI {market_regime.rsi14:.1f}). "
        "Reduce position size or wait for Nifty to reclaim its 20 EMA."
        if flagged
        else None
    )

    return VerificationResult(
        outlook=outlook,
        confidence_score=confidence,
        news_sentiment=news_sentiment,
        technical_alignment=alignment,
        verification_engine=engine_label,
        verification_summary=summary,
        catalysts=catalysts[:4],
        risks=risks[:3],
        trade_plan=trade_plan,
        flagged_weak_market=flagged,
        market_warning=market_warning,
    )


def verify_with_gemini(
    symbol: str,
    company_name: str,
    sector: str,
    technicals: TechnicalIndicators,
    news: list[NewsItem],
    market_regime: NiftyMarketRegime,
    financials: Optional[BasicFinancials] = None,
    mode: str = "analyzer",
) -> VerificationResult:
    """
    Gemini-powered Verification Agent:
    Cross-checks news & brokerage catalysts against technical indicators and Nifty 50 regime,
    and outputs validated Entry, Stop-Loss invalidation level, and Target (3%-6% upside).
    """
    if not is_gemini_configured():
        return _deterministic_verify(
            symbol=symbol,
            company_name=company_name,
            technicals=technicals,
            news=news,
            market_regime=market_regime,
            mode=mode,
        )

    news_lines = []
    for idx, n in enumerate(news[:8], 1):
        tag = f"BROKERAGE ({n.broker_name})" if n.category == "brokerage_call" else "NEWS"
        news_lines.append(f"{idx}. [{tag}] [{n.source}] ({n.published_at}) {n.title} | {n.summary[:140]}")
    news_block = "\n".join(news_lines) if news_lines else "No fresh stock-specific headlines found in last 7 days."

    fin_block = "Not provided"
    if financials:
        fin_block = (
            f"Market Cap: ₹{financials.market_cap_cr} Cr | Trailing P/E: {financials.trailing_pe} | "
            f"Forward P/E: {financials.forward_pe} | P/B: {financials.price_to_book} | "
            f"ROE: {financials.roe_pct}% | Profit Margin: {financials.profit_margin_pct}% | "
            f"Revenue Growth: {financials.revenue_growth_pct}% | Debt/Equity: {financials.debt_to_equity} | "
            f"52W Range: ₹{financials.week52_low} - ₹{financials.week52_high}"
        )

    prompt = f"""You are a senior Indian equity (NSE) 1-to-7 day swing trading Verification Agent.
Your job is to cross-check recent news/brokerage catalysts against technical price structure and the Nifty 50 market regime, then produce a disciplined swing trade plan targeting 3% to 6% upside over 1–7 trading days.

STOCK: {company_name} ({symbol}.NS) | Sector: {sector}
MODE: {"Top Swing Pick Validation" if mode == "swing_pick" else "1-Week Stock Analyzer Outlook"}

NIFTY 50 MARKET GUARDRAIL:
- Regime: {market_regime.regime} (is_weak={market_regime.is_weak})
- Nifty Close: {market_regime.last_price} ({market_regime.change_pct:+.2f}%), 20 EMA: {market_regime.ema20}, 50 EMA: {market_regime.ema50}, RSI(14): {market_regime.rsi14}

TECHNICAL INDICATORS (Daily, pandas-ta):
- Last Price (LTP): ₹{technicals.last_price} ({technicals.change_pct:+.2f}% today, {technicals.five_day_return_pct:+.2f}% 5D, {technicals.twenty_day_return_pct:+.2f}% 20D)
- 20 EMA: ₹{technicals.ema20} ({technicals.price_vs_ema20_pct:+.2f}% vs LTP)
- 50 EMA: ₹{technicals.ema50} ({technicals.price_vs_ema50_pct:+.2f}% vs LTP)
- EMA Structure: {technicals.ema_trend}
- RSI(14): {technicals.rsi14} ({technicals.rsi_zone})
- ATR(14): ₹{technicals.atr14} ({technicals.atr_pct:.2f}% of price)
- Relative Volume (RVOL): {technicals.relative_volume}x (20D avg vol: {technicals.avg_volume_20d:,})
- 10-Day Swing Low / High: ₹{technicals.recent_swing_low} / ₹{technicals.recent_swing_high}

BASIC FINANCIALS:
{fin_block}

RECENT NEWS & BROKERAGE CALLS (Moneycontrol, Economic Times, Web Search):
{news_block}

STRICT RULES:
1. Cross-check whether news sentiment CONFIRMS or DIVERGES from the technical trend (20/50 EMA, RSI, RVOL).
2. If Nifty 50 is WEAK (is_weak=true), lower confidence score accordingly and explicitly note broader market weakness in risks.
3. For BUY/HOLD setups, calculate:
   - entry_price near LTP (₹{technicals.last_price})
   - stop_loss strictly BELOW entry (1.5%–3.8% risk, anchored to ATR(14) or recent swing support)
   - target_price strictly between +3.0% and +6.0% ABOVE entry for a 1–7 day swing trade
4. Provide a crystal-clear stop_loss_invalidation string explaining what breaks the setup.
5. Return ONLY valid JSON matching this exact schema:
{{
  "outlook": "BUY" | "HOLD" | "SELL",
  "confidence_score": <integer 0-100>,
  "news_sentiment": "BULLISH" | "NEUTRAL" | "BEARISH",
  "technical_alignment": "ALIGNED" | "MIXED" | "DIVERGENT",
  "verification_summary": "<2-3 concise sentences explaining how news & brokerage catalysts cross-check against technicals and Nifty regime>",
  "catalysts": ["<bullet 1>", "<bullet 2>", "<bullet 3>"],
  "risks": ["<risk 1>", "<risk 2>"],
  "entry_price": <number>,
  "stop_loss": <number>,
  "target_price": <number>,
  "holding_horizon": "2–5 trading days",
  "stop_loss_invalidation": "<explicit price & technical invalidation trigger>"
}}"""

    try:
        client = genai.Client(api_key=settings.GEMINI_API_KEY)
        response = client.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.2,
            ),
        )
        raw_text = (response.text or "").strip()
        payload = json.loads(raw_text)

        outlook = str(payload.get("outlook", "HOLD")).upper()
        if outlook not in ("BUY", "HOLD", "SELL"):
            outlook = "HOLD"

        news_sentiment = str(payload.get("news_sentiment", "NEUTRAL")).upper()
        if news_sentiment not in ("BULLISH", "NEUTRAL", "BEARISH"):
            news_sentiment = "NEUTRAL"

        alignment = str(payload.get("technical_alignment", "MIXED")).upper()
        if alignment not in ("ALIGNED", "MIXED", "DIVERGENT"):
            alignment = "MIXED"

        confidence = int(payload.get("confidence_score", 60))
        if market_regime.is_weak and outlook == "BUY":
            confidence = min(confidence, 76)
        confidence = max(15, min(96, confidence))

        def _num(val) -> Optional[float]:
            try:
                return float(val) if val is not None else None
            except (TypeError, ValueError):
                return None

        trade_plan = _compute_baseline_levels(
            technicals=technicals,
            outlook=outlook,
            market_regime=market_regime,
            suggested_entry=_num(payload.get("entry_price")),
            suggested_sl=_num(payload.get("stop_loss")),
            suggested_target=_num(payload.get("target_price")),
            invalidation_hint=str(payload.get("stop_loss_invalidation", "")).strip() or None,
        )
        if payload.get("holding_horizon"):
            trade_plan.holding_horizon = str(payload["holding_horizon"])[:30]

        catalysts = [str(c).strip() for c in payload.get("catalysts", []) if str(c).strip()][:4]
        risks = [str(r).strip() for r in payload.get("risks", []) if str(r).strip()][:3]

        flagged = market_regime.is_weak
        market_warning = (
            f"FLAGGED: Nifty 50 trend filter is WEAK ({market_regime.last_price:,.1f}, RSI {market_regime.rsi14:.1f}). "
            "Trade smaller size or wait for index strength."
            if flagged
            else None
        )

        return VerificationResult(
            outlook=outlook,
            confidence_score=confidence,
            news_sentiment=news_sentiment,
            technical_alignment=alignment,
            verification_engine=f"Gemini AI ({settings.GEMINI_MODEL})",
            verification_summary=str(payload.get("verification_summary", "")).strip()
            or f"Gemini cross-checked {symbol} technicals against recent news & brokerage flow.",
            catalysts=catalysts,
            risks=risks,
            trade_plan=trade_plan,
            flagged_weak_market=flagged,
            market_warning=market_warning,
        )

    except Exception as exc:
        logger.warning("Gemini verification failed for %s (%s); using deterministic fallback.", symbol, exc)
        return _deterministic_verify(
            symbol=symbol,
            company_name=company_name,
            technicals=technicals,
            news=news,
            market_regime=market_regime,
            mode=mode,
            engine_label="Quantitative Fallback (Gemini API unavailable)",
        )

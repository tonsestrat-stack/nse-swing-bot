"""Offline unit tests verifying pandas-ta indicators, 3-6% swing target guardrails, and Nifty weak-market flagging."""
import numpy as np
import pandas as pd

from app.models import NewsItem, NiftyMarketRegime
from app.services.gemini_agent import _compute_baseline_levels, _deterministic_verify
from app.services.market_data import compute_indicators, normalize_nse_symbol


def _make_sample_ohlcv(n: int = 80, trend: float = 0.003) -> pd.DataFrame:
    dates = pd.bdate_range("2026-07-01", periods=n)
    rng = np.random.default_rng(42)
    closes = [1000.0]
    for _ in range(1, n):
        closes.append(closes[-1] * (1.0 + trend + rng.normal(0, 0.008)))
    closes = np.array(closes)
    highs = closes * 1.012
    lows = closes * 0.988
    opens = closes * 0.999
    vols = rng.integers(800_000, 1_500_000, size=n)
    vols[-1] = 2_400_000  # High relative volume breakout bar
    return pd.DataFrame(
        {"Open": opens, "High": highs, "Low": lows, "Close": closes, "Volume": vols},
        index=dates,
    )


def run_tests() -> None:
    assert normalize_nse_symbol(" reliance ") == ("RELIANCE", "RELIANCE.NS")
    assert normalize_nse_symbol("TCS.NS") == ("TCS", "TCS.NS")

    df = _make_sample_ohlcv(80, trend=0.003)
    _, tech = compute_indicators(df)
    assert tech.ema20 > tech.ema50, f"Expected EMA20 > EMA50, got {tech.ema20} vs {tech.ema50}"
    assert 0 <= tech.rsi14 <= 100
    assert tech.atr14 > 0
    assert tech.relative_volume > 1.5

    bull_nifty = NiftyMarketRegime(
        last_price=25200.0,
        change_pct=0.65,
        five_day_change_pct=1.8,
        ema20=24900.0,
        ema50=24500.0,
        rsi14=61.0,
        regime="BULLISH",
        is_weak=False,
        trend_summary="Bullish",
        guardrail_message="Healthy",
        updated_at="2026-12-12T00:00:00Z",
    )
    weak_nifty = bull_nifty.model_copy(
        update={"regime": "WEAK", "is_weak": True, "rsi14": 39.0, "last_price": 23800.0}
    )

    # Verify strict 3%-6% target clamping even if an LLM suggests an extreme target
    plan = _compute_baseline_levels(
        tech, outlook="BUY", market_regime=bull_nifty, suggested_target=tech.last_price * 1.40
    )
    assert 3.0 <= plan.expected_upside_pct <= 6.0, f"Target upside out of 3-6% band: {plan.expected_upside_pct}"
    assert plan.stop_loss < plan.entry_price
    assert plan.risk_reward_ratio > 0.8
    assert "₹" in plan.stop_loss_invalidation

    news = [
        NewsItem(
            title="Jefferies upgrades Reliance to Buy with target price Rs 1600",
            source="Economic Times (Brokerage Recos)",
            url="https://example.com/1",
            published_at="2026-12-12 09:00 UTC",
            category="brokerage_call",
            broker_name="Jefferies",
            sentiment_hint="BULLISH",
        )
    ]

    v_bull = _deterministic_verify("RELIANCE", "Reliance Industries", tech, news, bull_nifty, mode="swing_pick")
    v_weak = _deterministic_verify("RELIANCE", "Reliance Industries", tech, news, weak_nifty, mode="swing_pick")
    assert v_bull.flagged_weak_market is False
    assert v_weak.flagged_weak_market is True
    assert v_weak.market_warning is not None and "WEAK" in v_weak.market_warning
    assert v_weak.confidence_score <= v_bull.confidence_score

    print("ALL BACKEND UNIT TESTS PASSED!")


if __name__ == "__main__":
    run_tests()

from __future__ import annotations

import asyncio
import json
import logging
import re
from datetime import datetime, timezone
from typing import Optional

import httpx
from cachetools import TTLCache
from google import genai
from google.genai import types

from app.config import (
    BROADER_NSE_DIRECTORY,
    GLOBAL_MACRO_TICKERS,
    NSE_SWING_UNIVERSE,
    settings,
)
from app.models import (
    BasicFinancials,
    ExpertRadarPick,
    ExpertRadarResponse,
    GlobalCue,
    GlobalMacroOutlook,
    NewsItem,
    NiftyMarketRegime,
)
from app.services.gemini_agent import is_gemini_configured, verify_with_gemini
from app.services.market_data import (
    _extract_ohlcv_df,
    _safe_yf_download,
    fetch_basic_financials,
    fetch_stock_technicals,
    get_nifty_regime,
)
from app.services.news_fetcher import (
    HTTP_HEADERS,
    _fetch_google_news_web_search,
    fetch_indian_rss_pool,
    fetch_stock_news_and_catalysts,
)

logger = logging.getLogger(__name__)

_macro_cache: TTLCache = TTLCache(maxsize=2, ttl=600)
_radar_cache: TTLCache = TTLCache(maxsize=4, ttl=600)


def fetch_global_macro_outlook(force_refresh: bool = False) -> GlobalMacroOutlook:
    """Fetch live global equity, bond yield, Brent crude, USD/INR, and India VIX cues."""
    if not force_refresh and "macro" in _macro_cache:
        return _macro_cache["macro"]

    tickers = [cfg["symbol"] for cfg in GLOBAL_MACRO_TICKERS]
    cues: list[GlobalCue] = []

    try:
        raw = _safe_yf_download(
            tickers=tickers,
            period="10d",
            interval="1d",
            group_by="ticker",
            auto_adjust=True,
            progress=False,
            threads=False,
        )
    except Exception as exc:
        logger.warning("Global macro batch download failed: %s", exc)
        raw = None

    positive_votes = 0
    negative_votes = 0

    for cfg in GLOBAL_MACRO_TICKERS:
        sym = cfg["symbol"]
        try:
            sub = _extract_ohlcv_df(raw, sym) if raw is not None else None
            if sub is None or len(sub) < 2:
                continue
            last_close = float(sub.iloc[-1]["Close"])
            prev_close = float(sub.iloc[-2]["Close"])
            chg_pct = round(((last_close - prev_close) / prev_close) * 100.0, 2) if prev_close else 0.0

            # Evaluate directional impact specifically on Indian equities
            signal = "NEUTRAL"
            if sym in ("^GSPC", "^IXIC"):
                if chg_pct >= 0.35:
                    signal = "POSITIVE"
                    positive_votes += 1
                elif chg_pct <= -0.5:
                    signal = "NEGATIVE"
                    negative_votes += 1
            elif sym == "^INDIAVIX":
                if last_close <= 15.5 and chg_pct <= 2.0:
                    signal = "POSITIVE"
                    positive_votes += 1
                elif last_close >= 19.0 or chg_pct >= 6.0:
                    signal = "NEGATIVE"
                    negative_votes += 1
            elif sym == "BZ=F":  # Brent crude: sharp spike hurts India (net oil importer)
                if chg_pct <= -0.8 or last_close < 76:
                    signal = "POSITIVE"
                    positive_votes += 1
                elif chg_pct >= 2.2 or last_close > 88:
                    signal = "NEGATIVE"
                    negative_votes += 1
            elif sym == "INR=X":  # Rising USD/INR = weakening Rupee (FII headwind)
                if chg_pct <= -0.15:
                    signal = "POSITIVE"
                    positive_votes += 1
                elif chg_pct >= 0.35:
                    signal = "NEGATIVE"
                    negative_votes += 1
            elif sym == "^TNX":  # US 10Y yield spike = EM/FII pressure
                if chg_pct <= -0.8 or last_close < 4.2:
                    signal = "POSITIVE"
                    positive_votes += 1
                elif chg_pct >= 1.5 or last_close > 4.65:
                    signal = "NEGATIVE"
                    negative_votes += 1

            cues.append(
                GlobalCue(
                    symbol=sym,
                    name=cfg["name"],
                    region=cfg["region"],
                    last_price=round(last_close, 2),
                    change_pct=chg_pct,
                    unit=cfg["unit"],
                    signal=signal,
                )
            )
        except Exception as exc:
            logger.debug("Skipping macro cue %s: %s", sym, exc)

    if positive_votes >= negative_votes + 2:
        stance = "RISK_ON"
        summary = (
            "Constructive global backdrop: benign volatility, supportive US equity cues, and manageable crude/yields "
            "favor broader NSE midcap & expert-backed breakout swings."
        )
    elif negative_votes >= positive_votes + 2:
        stance = "RISK_OFF"
        summary = (
            "Cautious global cues: elevated yields, crude/FX pressure, or US tech weakness warrant tighter stop-losses "
            "and selective sizing outside Nifty 50 leaders."
        )
    else:
        stance = "MIXED"
        summary = (
            "Mixed global macro tape: focus on stocks with strong domestic brokerage conviction, earnings/order-book "
            "catalysts, and clean fundamental support."
        )

    outlook = GlobalMacroOutlook(
        stance=stance,
        summary=summary,
        cues=cues,
        updated_at=datetime.now(timezone.utc).isoformat(),
    )
    _macro_cache["macro"] = outlook
    return outlook


def _score_fundamentals(fin: BasicFinancials) -> tuple[str, str]:
    """Map live financials into a clear Fundamental Health Rating and concise 1-line summary."""
    score = 50
    highlights: list[str] = []

    if fin.roe_pct is not None:
        if fin.roe_pct >= 16:
            score += 18
            highlights.append(f"Strong ROE {fin.roe_pct:.1f}%")
        elif fin.roe_pct >= 10:
            score += 8
            highlights.append(f"Healthy ROE {fin.roe_pct:.1f}%")
        elif fin.roe_pct < 5:
            score -= 12
            highlights.append(f"Low ROE {fin.roe_pct:.1f}%")

    if fin.revenue_growth_pct is not None:
        if fin.revenue_growth_pct >= 15:
            score += 16
            highlights.append(f"Rev growth +{fin.revenue_growth_pct:.1f}% YoY")
        elif fin.revenue_growth_pct >= 6:
            score += 7
            highlights.append(f"Steady rev +{fin.revenue_growth_pct:.1f}%")
        elif fin.revenue_growth_pct < 0:
            score -= 12
            highlights.append(f"Rev contraction {fin.revenue_growth_pct:.1f}%")

    if fin.profit_margin_pct is not None:
        if fin.profit_margin_pct >= 12:
            score += 10
            highlights.append(f"Margin {fin.profit_margin_pct:.1f}%")
        elif fin.profit_margin_pct < 3:
            score -= 8

    if fin.trailing_pe is not None:
        if 8 <= fin.trailing_pe <= 35:
            score += 8
            highlights.append(f"Reasonable P/E {fin.trailing_pe:.1f}×")
        elif fin.trailing_pe > 65:
            score -= 8
            highlights.append(f"Rich P/E {fin.trailing_pe:.1f}×")
        elif fin.trailing_pe > 35:
            highlights.append(f"Growth P/E {fin.trailing_pe:.1f}×")

    if fin.debt_to_equity is not None and fin.debt_to_equity > 150:
        score -= 10
        highlights.append(f"High D/E {fin.debt_to_equity:.0f}%")

    if fin.market_cap_cr is not None:
        highlights.insert(0, f"MCap ₹{int(fin.market_cap_cr):,} Cr")

    if score >= 68:
        rating = "STRONG"
    elif score >= 48:
        rating = "MODERATE"
    else:
        rating = "CAUTIOUS"

    summary = " · ".join(highlights[:4]) if highlights else "Limited fundamental telemetry; rely on technical structure & strict SL."
    return rating, summary


def _build_global_macro_fit(
    sector: str,
    regime: NiftyMarketRegime,
    macro: GlobalMacroOutlook,
) -> str:
    """Map stock sector to live Nifty 50 regime + global macro cues."""
    sec = (sector or "").lower()
    cue_map = {c.symbol: c for c in macro.cues}
    vix = cue_map.get("^INDIAVIX")
    nasdaq = cue_map.get("^IXIC")
    brent = cue_map.get("BZ=F")
    inr = cue_map.get("INR=X")

    notes: list[str] = []
    if any(k in sec for k in ("it", "tech", "software", "pharma", "health")):
        if nasdaq:
            notes.append(f"Nasdaq {nasdaq.change_pct:+.2f}% sets export/tech tone")
        if inr:
            notes.append(f"USD/INR at ₹{inr.last_price:.2f} ({inr.change_pct:+.2f}%) supports export margins")
    elif any(k in sec for k in ("oil", "gas", "chem", "paint", "aviat", "energy", "power", "renew")):
        if brent:
            notes.append(f"Brent Crude at ${brent.last_price:.1f} ({brent.change_pct:+.2f}%) directly shapes margin outlook")
    elif any(k in sec for k in ("bank", "nbfc", "fin", "capital market", "insur", "real")):
        if vix:
            notes.append(f"India VIX at {vix.last_price:.1f} supports domestic credit/cap-market flows")
    else:
        if vix:
            notes.append(f"India VIX at {vix.last_price:.1f} with {macro.stance.replace('_', ' ')} global tone")

    nifty_note = (
        f"Nifty 50 is WEAK (RSI {regime.rsi14:.1f}) — reduce beta exposure"
        if regime.is_weak
        else f"Nifty 50 {regime.regime.lower()} tape (RSI {regime.rsi14:.1f}) supports swing continuation"
    )
    notes.append(nifty_note)
    return "; ".join(notes) + "."


def _extract_gemini_discovered_symbols(headlines: list[NewsItem]) -> list[dict[str, str]]:
    """Ask Gemini to extract high-conviction non-Top-35 NSE stocks mentioned in live news/brokerage headlines."""
    if not is_gemini_configured() or not headlines:
        return []

    top35_set = set(NSE_SWING_UNIVERSE.keys())
    lines = []
    for idx, item in enumerate(headlines[:45], 1):
        tag = f"BROKERAGE:{item.broker_name}" if item.category == "brokerage_call" else "NEWS"
        lines.append(f"{idx}. [{tag}] {item.title}")

    prompt = (
        "You are an Indian equity (NSE) research desk scanner. From the following live Indian market headlines "
        "and brokerage recommendations, extract up to 8 promising NSE-listed stocks that are NOT in this excluded list:\n"
        f"EXCLUDED (already scanned): {', '.join(sorted(top35_set))}\n\n"
        "HEADLINES:\n" + "\n".join(lines) + "\n\n"
        "Rules:\n"
        "- Only return genuine NSE equity ticker symbols (uppercase, WITHOUT .NS suffix, e.g. DIXON, CDSL, POLYCAB, MAZDOCK, PERSISTENT).\n"
        "- Prioritize stocks with explicit brokerage BUY/upgrade/target-price calls, strong order wins, earnings beats, or high-momentum catalysts.\n"
        "- Skip indices (NIFTY, SENSEX, BANKNIFTY), mutual funds, commodities, and excluded Top 35 stocks.\n"
        "- Return ONLY valid JSON array of objects:\n"
        '[{"symbol": "DIXON", "company_name": "Dixon Technologies", "reason": "Brokerage upgrade / order catalyst"}]'
    )

    try:
        client = genai.Client(api_key=settings.GEMINI_API_KEY)
        resp = client.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.1,
            ),
        )
        data = json.loads((resp.text or "[]").strip())
        if not isinstance(data, list):
            return []
        out: list[dict[str, str]] = []
        seen: set[str] = set()
        for row in data:
            if not isinstance(row, dict):
                continue
            sym = re.sub(r"[^A-Z0-9&-]", "", str(row.get("symbol", "")).upper().replace(".NS", ""))
            if not sym or len(sym) < 2 or len(sym) > 15 or sym in top35_set or sym in seen:
                continue
            seen.add(sym)
            out.append(
                {
                    "symbol": sym,
                    "company_name": str(row.get("company_name", sym)).strip() or sym,
                    "reason": str(row.get("reason", "Expert / News catalyst")).strip()[:160],
                }
            )
        return out[:8]
    except Exception as exc:
        logger.debug("Gemini radar symbol extraction failed (%s); relying on directory matcher.", exc)
        return []


def _match_directory_from_headlines(headlines: list[NewsItem]) -> dict[str, dict]:
    """Deterministically map live Indian brokerage calls & news headlines to non-Top-35 NSE stocks."""
    top35_set = set(NSE_SWING_UNIVERSE.keys())
    hits: dict[str, dict] = {}

    for sym, meta in BROADER_NSE_DIRECTORY.items():
        if sym in top35_set:
            continue
        aliases = [str(a) for a in meta.get("aliases", [])]
        # Build strict word-boundary patterns to avoid false substring matches (e.g. 'REC' inside 'record')
        terms = [t for t in [sym, str(meta["name"]), *aliases] if len(t) >= 3]
        patterns = [re.compile(rf"\b{re.escape(term)}\b", re.IGNORECASE) for term in terms]

        matched_items: list[NewsItem] = []
        score = 0
        brokers: set[str] = set()

        for item in headlines:
            haystack = f"{item.title} {item.summary}"
            if any(p.search(haystack) for p in patterns):
                matched_items.append(item)
                if item.category == "brokerage_call":
                    score += 5
                    if item.broker_name:
                        brokers.add(item.broker_name)
                else:
                    score += 2
                if item.sentiment_hint == "BULLISH":
                    score += 3
                elif item.sentiment_hint == "BEARISH":
                    score -= 2

        if matched_items and score > 0:
            top_item = sorted(
                matched_items,
                key=lambda x: (1 if x.category == "brokerage_call" else 0, 1 if x.sentiment_hint == "BULLISH" else 0),
                reverse=True,
            )[0]
            hits[sym] = {
                "symbol": sym,
                "company_name": str(meta["name"]),
                "sector": str(meta["sector"]),
                "score": score,
                "brokers": sorted(brokers),
                "matched_news": matched_items[:6],
                "discovery_source": (
                    f"{top_item.broker_name} Call"
                    if top_item.broker_name
                    else ("Brokerage Recommendation" if top_item.category == "brokerage_call" else "Buzzing Market News")
                ),
                "discovery_reason": top_item.title[:160],
            }

    return hits


async def _fetch_expert_discovery_feed(force_refresh: bool = False) -> list[NewsItem]:
    """Combine Indian RSS feeds with targeted Google News queries for brokerage calls & high-momentum catalysts."""
    rss_pool = await fetch_indian_rss_pool(force_refresh=force_refresh)

    queries = [
        ("India stock buy target price brokerage NSE", "Brokerage Recos"),
        ("Moneycontrol buy call target price stock NSE", "Expert Calls"),
        ("NSE stock bags order upgrade breakout rally India", "Market Catalysts"),
    ]

    async with httpx.AsyncClient(headers=HTTP_HEADERS, follow_redirects=True) as client:
        web_results = await asyncio.gather(
            *[_fetch_google_news_web_search(client, q, label) for q, label in queries],
            return_exceptions=True,
        )

    combined: list[NewsItem] = list(rss_pool)
    seen: set[str] = {re.sub(r"[^a-z0-9]", "", item.title.lower())[:70] for item in combined}

    for res in web_results:
        if isinstance(res, list):
            for item in res:
                norm = re.sub(r"[^a-z0-9]", "", item.title.lower())[:70]
                if norm and norm not in seen:
                    seen.add(norm)
                    combined.append(item)

    # Prioritize brokerage calls and bullish news at the top
    combined.sort(
        key=lambda x: (
            1 if x.category == "brokerage_call" else 0,
            1 if x.sentiment_hint == "BULLISH" else 0,
        ),
        reverse=True,
    )
    return combined


async def _evaluate_radar_candidate(
    cand: dict,
    regime: NiftyMarketRegime,
    macro: GlobalMacroOutlook,
    force_refresh: bool,
) -> Optional[ExpertRadarPick]:
    sym = cand["symbol"]
    try:
        tech_task = asyncio.to_thread(fetch_stock_technicals, sym, force_refresh)
        fin_task = asyncio.to_thread(fetch_basic_financials, sym)
        (base_sym, ticker, technicals, history), financials = await asyncio.gather(tech_task, fin_task)
    except Exception as exc:
        logger.debug("Expert Radar candidate %s skipped (invalid/no OHLCV): %s", sym, exc)
        return None

    # Fetch rich stock-specific news and merge with the discovery headlines
    stock_news = await fetch_stock_news_and_catalysts(
        symbol=base_sym,
        company_name=financials.company_name or cand.get("company_name", base_sym),
        max_items=6,
        force_refresh=force_refresh,
    )
    merged_news: list[NewsItem] = []
    seen_titles: set[str] = set()
    for item in [*cand.get("matched_news", []), *stock_news]:
        norm = re.sub(r"[^a-z0-9]", "", item.title.lower())[:65]
        if norm and norm not in seen_titles:
            seen_titles.add(norm)
            merged_news.append(item)

    sector = financials.sector if financials.sector not in ("", "N/A") else cand.get("sector", "NSE Midcap")
    company_name = financials.company_name if financials.company_name != base_sym else cand.get("company_name", base_sym)

    fundamental_rating, fundamental_summary = _score_fundamentals(financials)
    global_macro_fit = _build_global_macro_fit(sector, regime, macro)

    verification = await asyncio.to_thread(
        verify_with_gemini,
        base_sym,
        company_name,
        sector,
        technicals,
        merged_news[:8],
        regime,
        financials,
        "swing_pick",
    )

    brokers = list(cand.get("brokers", []))
    for n in merged_news:
        if n.broker_name and n.broker_name not in brokers:
            brokers.append(n.broker_name)

    return ExpertRadarPick(
        symbol=base_sym,
        ticker=ticker,
        company_name=company_name,
        sector=sector,
        discovery_source=cand.get("discovery_source", "Expert / News Radar"),
        discovery_reason=cand.get("discovery_reason", "Fresh brokerage & news momentum catalyst"),
        broker_mentions=brokers[:4],
        fundamental_rating=fundamental_rating,
        fundamental_summary=fundamental_summary,
        global_macro_fit=global_macro_fit,
        financials=financials,
        technicals=technicals,
        verification=verification,
        news=merged_news[:6],
        sparkline=history[-20:],
        updated_at=datetime.now(timezone.utc).isoformat(),
    )


async def get_expert_radar_picks(limit: int = 6, force_refresh: bool = False) -> ExpertRadarResponse:
    """Discover non-Top-35 NSE stocks from live news & expert calls and validate against fundamentals, technicals, and global outlook."""
    cache_key = f"radar:{limit}"
    if not force_refresh and cache_key in _radar_cache:
        return _radar_cache[cache_key]

    regime_task = asyncio.to_thread(get_nifty_regime, force_refresh)
    macro_task = asyncio.to_thread(fetch_global_macro_outlook, force_refresh)
    feed_task = _fetch_expert_discovery_feed(force_refresh=force_refresh)

    regime, macro, headlines = await asyncio.gather(regime_task, macro_task, feed_task)

    # 1. Deterministic match across 120+ liquid NSE midcap/thematic names
    dir_hits = _match_directory_from_headlines(headlines)

    # 2. Gemini dynamic extraction for any additional stocks mentioned in fresh headlines
    gemini_hits = await asyncio.to_thread(_extract_gemini_discovered_symbols, headlines)
    for g in gemini_hits:
        sym = g["symbol"]
        if sym in dir_hits:
            dir_hits[sym]["score"] += 4
        else:
            meta = BROADER_NSE_DIRECTORY.get(sym, {})
            dir_hits[sym] = {
                "symbol": sym,
                "company_name": str(meta.get("name", g["company_name"])),
                "sector": str(meta.get("sector", "NSE Equity")),
                "score": 6,
                "brokers": [],
                "matched_news": [],
                "discovery_source": "AI News & Expert Extraction",
                "discovery_reason": g["reason"],
            }

    # Sort discovered candidates by discovery conviction score
    ranked_candidates = sorted(dir_hits.values(), key=lambda x: x["score"], reverse=True)

    # Fallback: if news feed was temporarily quiet, evaluate high-momentum thematic leaders outside Top 35
    if len(ranked_candidates) < limit:
        existing = {c["symbol"] for c in ranked_candidates}
        fallback_syms = ["DIXON", "CDSL", "PERSISTENT", "POLYCAB", "MAZDOCK", "CUMMINSIND", "COFORGE", "MAXHEALTH"]
        for sym in fallback_syms:
            if sym not in existing and sym in BROADER_NSE_DIRECTORY:
                meta = BROADER_NSE_DIRECTORY[sym]
                ranked_candidates.append(
                    {
                        "symbol": sym,
                        "company_name": str(meta["name"]),
                        "sector": str(meta["sector"]),
                        "score": 1,
                        "brokers": [],
                        "matched_news": [],
                        "discovery_source": "High-Beta Midcap Watchlist",
                        "discovery_reason": f"Liquid {meta['sector']} leader screened for catalyst & technical breakout",
                    }
                )

    candidates_to_eval = ranked_candidates[: max(limit + 3, 9)]
    evaluated = await asyncio.gather(
        *[_evaluate_radar_candidate(cand, regime, macro, force_refresh) for cand in candidates_to_eval],
        return_exceptions=True,
    )

    picks: list[ExpertRadarPick] = [item for item in evaluated if isinstance(item, ExpertRadarPick)]
    picks.sort(
        key=lambda p: (
            1 if p.verification.outlook == "BUY" else 0,
            1 if p.fundamental_rating == "STRONG" else (0.5 if p.fundamental_rating == "MODERATE" else 0),
            p.verification.confidence_score,
            len(p.broker_mentions),
        ),
        reverse=True,
    )

    response = ExpertRadarResponse(
        market_regime=regime,
        global_outlook=macro,
        picks=picks[:limit],
        headlines_scanned=len(headlines),
        candidates_discovered=len(dir_hits),
        gemini_enabled=is_gemini_configured(),
        generated_at=datetime.now(timezone.utc).isoformat(),
    )
    _radar_cache[cache_key] = response
    return response

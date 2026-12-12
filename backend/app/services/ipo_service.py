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

from app.config import IPO_RSS_FEEDS, settings
from app.models import GlobalMacroOutlook, IpoCornerResponse, IpoEntry, NewsItem, NiftyMarketRegime
from app.services.expert_radar import fetch_global_macro_outlook
from app.services.gemini_agent import is_gemini_configured
from app.services.market_data import get_nifty_regime
from app.services.news_fetcher import (
    HTTP_HEADERS,
    _fetch_google_news_web_search,
    _fetch_single_rss,
)

logger = logging.getLogger(__name__)

_ipo_cache: TTLCache = TTLCache(maxsize=2, ttl=600)


async def _fetch_live_ipo_news() -> list[NewsItem]:
    """Fetch live Indian IPO headlines from ET, Moneycontrol, and Google News India."""
    queries = [
        ("India IPO subscription GMP price band open NSE BSE", "IPO Live"),
        ("upcoming IPO India SEBI DRHP launch price band", "Upcoming IPOs"),
        ("India IPO listing gains debut NSE BSE allotment", "IPO Listings"),
    ]

    async with httpx.AsyncClient(headers=HTTP_HEADERS, follow_redirects=True) as client:
        rss_tasks = [_fetch_single_rss(client, cfg) for cfg in IPO_RSS_FEEDS]
        web_tasks = [_fetch_google_news_web_search(client, q, label) for q, label in queries]
        results = await asyncio.gather(*rss_tasks, *web_tasks, return_exceptions=True)

    items: list[NewsItem] = []
    seen: set[str] = set()
    for res in results:
        if isinstance(res, list):
            for item in res:
                # Filter to genuinely IPO-related items
                low = f"{item.title} {item.summary}".lower()
                if not any(k in low for k in ("ipo", "drhp", "rhp", "gmp", "allotment", "listing", "price band", "sme")):
                    continue
                norm = re.sub(r"[^a-z0-9]", "", item.title.lower())[:70]
                if norm and norm not in seen:
                    seen.add(norm)
                    items.append(item)

    return items[:30]


def _extract_ipos_with_gemini(
    articles: list[NewsItem],
    regime: NiftyMarketRegime,
    macro: GlobalMacroOutlook,
) -> list[IpoEntry]:
    """Extract structured Indian IPO cards strictly grounded in live IPO headlines."""
    if not is_gemini_configured() or not articles:
        return []

    lines = []
    for idx, a in enumerate(articles[:25], 1):
        lines.append(
            f"{idx}. [{a.source}] ({a.published_at}) {a.title} | {a.summary[:160]} | URL: {a.url}"
        )

    prompt = (
        "You are an Indian IPO desk analyst (NSE/BSE Mainboard & SME). "
        "From the live Indian IPO news articles below, extract up to 8 distinct, specific company IPOs.\n\n"
        f"MARKET CONTEXT: Nifty 50 is {regime.regime} ({regime.last_price}, RSI {regime.rsi14}), Global Outlook: {macro.stance}.\n\n"
        "ARTICLES:\n" + "\n".join(lines) + "\n\n"
        "STRICT RULES:\n"
        "1. ONLY extract real company IPOs explicitly named in the articles above. Skip generic roundup articles with no specific company.\n"
        "2. NEVER fabricate price bands, issue sizes, subscription numbers, or GMP figures. Use null if not explicitly stated in the article text.\n"
        "3. Preserve the exact source_index (1-based) of the best matching article so we attach the genuine URL.\n"
        "4. Classify status as one of: OPEN, UPCOMING, LISTED_RECENTLY, WATCHLIST.\n"
        "5. Classify segment as MAINBOARD or SME.\n"
        "6. Classify listing_outlook as POSITIVE, NEUTRAL, or CAUTIOUS based on article buzz + Nifty regime.\n"
        "7. Return ONLY valid JSON array:\n"
        '[{"company_name": "...", "segment": "MAINBOARD", "status": "OPEN", '
        '"price_band": "₹420–₹442" or null, "issue_size": "₹1,200 Cr" or null, '
        '"subscription_or_gmp_buzz": "Subscribed 4.2x; GMP ~12%" or null, '
        '"listing_outlook": "POSITIVE", "summary": "1-2 concise sentences", '
        '"key_positives": ["bullet 1", "bullet 2"], "key_risks": ["risk 1"], "source_index": 1}]'
    )

    try:
        client = genai.Client(api_key=settings.GEMINI_API_KEY)
        resp = client.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.15,
            ),
        )
        raw = json.loads((resp.text or "[]").strip())
        if not isinstance(raw, list):
            return []

        entries: list[IpoEntry] = []
        seen_names: set[str] = set()
        for row in raw:
            if not isinstance(row, dict):
                continue
            name = str(row.get("company_name", "")).strip()
            if not name or len(name) < 3:
                continue
            norm_name = re.sub(r"[^a-z0-9]", "", name.lower())
            if norm_name in seen_names:
                continue
            seen_names.add(norm_name)

            idx = row.get("source_index", 1)
            art = articles[idx - 1] if isinstance(idx, int) and 1 <= idx <= len(articles) else articles[0]

            segment = str(row.get("segment", "MAINBOARD")).upper()
            if segment not in ("MAINBOARD", "SME"):
                segment = "MAINBOARD"

            status = str(row.get("status", "UPCOMING")).upper()
            if status not in ("OPEN", "UPCOMING", "LISTED_RECENTLY", "WATCHLIST"):
                status = "UPCOMING"

            outlook = str(row.get("listing_outlook", "NEUTRAL")).upper()
            if outlook not in ("POSITIVE", "NEUTRAL", "CAUTIOUS"):
                outlook = "NEUTRAL"

            def _opt_str(val) -> Optional[str]:
                if val is None:
                    return None
                s = str(val).strip()
                return s if s and s.lower() not in ("null", "none", "n/a") else None

            entries.append(
                IpoEntry(
                    company_name=name[:80],
                    segment=segment,
                    status=status,
                    price_band=_opt_str(row.get("price_band")),
                    issue_size=_opt_str(row.get("issue_size")),
                    subscription_or_gmp_buzz=_opt_str(row.get("subscription_or_gmp_buzz")),
                    listing_outlook=outlook,
                    summary=str(row.get("summary", art.title)).strip()[:240],
                    key_positives=[str(p).strip() for p in row.get("key_positives", []) if str(p).strip()][:3],
                    key_risks=[str(r).strip() for r in row.get("key_risks", []) if str(r).strip()][:2],
                    source=art.source,
                    url=art.url,
                    published_at=art.published_at,
                )
            )
        return entries[:8]
    except Exception as exc:
        logger.debug("Gemini IPO extraction failed (%s); using deterministic parser.", exc)
        return []


def _extract_ipos_deterministic(
    articles: list[NewsItem],
    regime: NiftyMarketRegime,
) -> list[IpoEntry]:
    """Deterministic fallback extractor that builds structured IPO cards directly from live headlines."""
    entries: list[IpoEntry] = []
    seen_names: set[str] = set()

    price_re = re.compile(r"(?:₹|Rs\.?\s*)\d[\d,]*(?:\s*[-–to]+\s*(?:₹|Rs\.?\s*)?\d[\d,]*)?", re.IGNORECASE)
    size_re = re.compile(r"(?:₹|Rs\.?\s*)\d[\d,.]*\s*(?:cr|crore|crores)", re.IGNORECASE)
    sub_re = re.compile(r"(?:subscribed\s+[\d.]+\s*x|[\d.]+\s*times\s+subscribed|gmp[^.,;]{0,35})", re.IGNORECASE)
    name_re = re.compile(r"([A-Z][A-Za-z0-9&\.\-\s]{2,42}?)\s+IPO\b")

    for art in articles:
        combined = f"{art.title} {art.summary}"
        m_name = name_re.search(art.title)
        if not m_name:
            continue
        raw_name = m_name.group(1).strip(" -:|,")
        # Filter generic lead-ins like "Upcoming", "New", "This Week"
        words = raw_name.split()
        while words and words[0].lower() in (
            "upcoming", "new", "latest", "check", "live", "today", "the", "how", "should", "why", "will", "what",
        ):
            words.pop(0)
        company_name = " ".join(words).strip()
        if not company_name or len(company_name) < 3 or len(company_name) > 45:
            continue

        norm = re.sub(r"[^a-z0-9]", "", company_name.lower())
        if norm in seen_names:
            continue
        seen_names.add(norm)

        low = combined.lower()
        segment = "SME" if "sme" in low else "MAINBOARD"
        if any(k in low for k in ("lists at", "listed at", "listing gain", "debuts", "listing pop", "allotment")):
            status = "LISTED_RECENTLY"
        elif any(k in low for k in ("opens today", "open for subscription", "day 1", "day 2", "day 3", "subscribed", "closes today")):
            status = "OPEN"
        elif any(k in low for k in ("drhp", "sebi nod", "sebi approval", "files papers", "upcoming")):
            status = "UPCOMING"
        else:
            status = "WATCHLIST"

        size_match = size_re.search(combined)
        price_match = price_re.search(combined)
        sub_match = sub_re.search(combined)

        price_band = price_match.group(0).strip() if price_match else None
        issue_size = size_match.group(0).strip() if size_match else None
        # Avoid duplicating issue size as price band
        if price_band and issue_size and price_band in issue_size:
            price_band = None
        buzz = sub_match.group(0).strip() if sub_match else None

        if art.sentiment_hint == "BULLISH" and not regime.is_weak:
            outlook = "POSITIVE"
        elif art.sentiment_hint == "BEARISH" or regime.is_weak:
            outlook = "CAUTIOUS"
        else:
            outlook = "NEUTRAL"

        positives = []
        if buzz:
            positives.append(f"Live market buzz: {buzz}")
        if not regime.is_weak:
            positives.append(f"Supportive Nifty 50 tape ({regime.regime}) aids primary-market sentiment")
        if not positives:
            positives.append("Active coverage across Indian financial media feeds")

        risks = []
        if segment == "SME":
            risks.append("SME IPOs carry higher lot sizes, lower post-listing liquidity, and sharper volatility")
        if regime.is_weak:
            risks.append(f"Nifty 50 weak-market guardrail active (RSI {regime.rsi14:.1f}) — listing gains may compress")
        if not risks:
            risks.append("Verify DRHP valuation, OFS vs fresh issue mix, and QIB Day-3 subscription before applying")

        entries.append(
            IpoEntry(
                company_name=f"{company_name} IPO",
                segment=segment,
                status=status,
                price_band=price_band,
                issue_size=issue_size,
                subscription_or_gmp_buzz=buzz,
                listing_outlook=outlook,
                summary=art.title,
                key_positives=positives[:2],
                key_risks=risks[:2],
                source=art.source,
                url=art.url,
                published_at=art.published_at,
            )
        )
        if len(entries) >= 8:
            break

    return entries


async def get_ipo_corner(force_refresh: bool = False) -> IpoCornerResponse:
    """Return live Indian IPO tracker cards, IPO news feed, and macro listing-environment outlook."""
    if not force_refresh and "ipo" in _ipo_cache:
        return _ipo_cache["ipo"]

    regime_task = asyncio.to_thread(get_nifty_regime, force_refresh)
    macro_task = asyncio.to_thread(fetch_global_macro_outlook, force_refresh)
    news_task = _fetch_live_ipo_news()

    regime, macro, ipo_news = await asyncio.gather(regime_task, macro_task, news_task)

    featured = await asyncio.to_thread(_extract_ipos_with_gemini, ipo_news, regime, macro)
    if not featured:
        featured = _extract_ipos_deterministic(ipo_news, regime)

    if regime.is_weak or macro.stance == "RISK_OFF":
        env_note = (
            f"Cautious IPO Listing Window: Nifty 50 is {regime.regime} (RSI {regime.rsi14:.1f}) with a "
            f"{macro.stance.replace('_', ' ')} global backdrop. Prioritize strong QIB Day-3 subscription, "
            "reasonable P/E vs listed peers, and fresh-issue capex over pure OFS."
        )
    elif regime.regime == "BULLISH" and macro.stance != "RISK_OFF":
        env_note = (
            f"Constructive IPO Listing Window: Bullish Nifty 50 tape ({regime.last_price:,.1f}, RSI {regime.rsi14:.1f}) "
            "and steady domestic liquidity support healthy listing demand — still verify Day-3 QIB book & valuations."
        )
    else:
        env_note = (
            f"Selective IPO Environment: Nifty 50 is {regime.regime} (RSI {regime.rsi14:.1f}) with "
            f"{macro.stance.replace('_', ' ')} global cues. Stick to fundamentally sound mainboard issues with strong institutional demand."
        )

    response = IpoCornerResponse(
        market_regime=regime,
        global_outlook=macro,
        ipo_environment_note=env_note,
        featured_ipos=featured,
        ipo_news_feed=ipo_news[:16],
        gemini_enabled=is_gemini_configured(),
        generated_at=datetime.now(timezone.utc).isoformat(),
    )
    _ipo_cache["ipo"] = response
    return response

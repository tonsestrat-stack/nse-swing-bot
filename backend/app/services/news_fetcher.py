from __future__ import annotations

import asyncio
import logging
import re
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Optional
from urllib.parse import quote_plus

import feedparser
import httpx
from bs4 import BeautifulSoup
from cachetools import TTLCache

from app.config import NSE_SWING_UNIVERSE, RSS_FEEDS, settings
from app.models import NewsItem

logger = logging.getLogger(__name__)

_rss_pool_cache: TTLCache = TTLCache(maxsize=4, ttl=settings.RSS_CACHE_TTL)
_stock_news_cache: TTLCache = TTLCache(maxsize=128, ttl=settings.RSS_CACHE_TTL)

HTTP_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "application/rss+xml, application/xml, text/xml, text/html;q=0.9, */*;q=0.8",
}

BROKERAGE_NAMES = [
    "Motilal Oswal",
    "Jefferies",
    "Morgan Stanley",
    "Goldman Sachs",
    "CLSA",
    "Nomura",
    "ICICI Direct",
    "ICICI Securities",
    "HDFC Securities",
    "Kotak Institutional",
    "Kotak Securities",
    "Axis Securities",
    "Nuvama",
    "Emkay",
    "JM Financial",
    "Prabhudas Lilladher",
    "Bernstein",
    "Macquarie",
    "UBS",
    "JPMorgan",
    "JP Morgan",
    "Citi",
    "Citigroup",
    "HSBC",
    "BofA",
    "Bank of America",
    "Sharekhan",
    "Anand Rathi",
    "Elara",
    "IIFL",
    "Antique",
]

BROKERAGE_KEYWORDS = [
    "target price",
    "brokerage",
    "upgrades",
    "upgrade",
    "downgrades",
    "downgrade",
    "outperform",
    "overweight",
    "underweight",
    "buy call",
    "buy rating",
    "sell rating",
    "accumulate",
    "reiterate",
    "initiates coverage",
    "upside of",
    "tp of",
]

BULLISH_CUES = [
    "upgrade",
    "buy",
    "outperform",
    "overweight",
    "surge",
    "rally",
    "jumps",
    "gains",
    "order win",
    "bagged",
    "bags order",
    "contract",
    "strong q",
    "beats estimates",
    "profit rises",
    "profit jumps",
    "record high",
    "breakout",
    "upside",
    "bullish",
    "expansion",
    "approval",
    "dividend",
    "buyback",
    "raises target",
    "hikes target",
]

BEARISH_CUES = [
    "downgrade",
    "sell",
    "underweight",
    "underperform",
    "slumps",
    "plunges",
    "tumbles",
    "falls",
    "drops",
    "misses estimates",
    "profit falls",
    "loss widens",
    "penalty",
    "probe",
    "sebi notice",
    "regulatory",
    "cuts target",
    "slashes target",
    "bearish",
    "resigns",
    "warning",
    "weak guidance",
]


def _clean_html(text: str) -> str:
    if not text:
        return ""
    soup = BeautifulSoup(text, "html.parser")
    cleaned = soup.get_text(" ", strip=True)
    return re.sub(r"\s+", " ", cleaned).strip()


def _parse_pub_date(raw_date: Optional[str]) -> str:
    if not raw_date:
        return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    try:
        dt = parsedate_to_datetime(raw_date)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    except Exception:
        return str(raw_date)[:25]


def _classify_item(title: str, summary: str, source_hint: str = "") -> tuple[str, Optional[str], str]:
    combined = f"{title} {summary}".lower()

    broker_found: Optional[str] = None
    for b in BROKERAGE_NAMES:
        if b.lower() in combined:
            broker_found = b
            break

    is_brokerage = (
        broker_found is not None
        or "reco" in source_hint.lower()
        or any(kw in combined for kw in BROKERAGE_KEYWORDS)
    )
    category = "brokerage_call" if is_brokerage else "news"

    bull_hits = sum(1 for kw in BULLISH_CUES if kw in combined)
    bear_hits = sum(1 for kw in BEARISH_CUES if kw in combined)
    if bull_hits > bear_hits:
        sentiment = "BULLISH"
    elif bear_hits > bull_hits:
        sentiment = "BEARISH"
    else:
        sentiment = "NEUTRAL"

    return category, broker_found, sentiment


async def _fetch_single_rss(client: httpx.AsyncClient, feed_cfg: dict[str, str]) -> list[NewsItem]:
    items: list[NewsItem] = []
    try:
        resp = await client.get(feed_cfg["url"], timeout=8.0)
        if resp.status_code != 200 or not resp.text:
            return items
        parsed = feedparser.parse(resp.text)
        for entry in parsed.entries[:35]:
            title = _clean_html(entry.get("title", ""))
            if not title:
                continue
            summary = _clean_html(entry.get("summary", "") or entry.get("description", ""))[:260]
            link = entry.get("link", "")
            published = _parse_pub_date(entry.get("published") or entry.get("updated"))
            category, broker, sentiment = _classify_item(title, summary, feed_cfg.get("category", ""))
            items.append(
                NewsItem(
                    title=title,
                    source=f"{feed_cfg['source']} ({feed_cfg['category']})",
                    url=link,
                    published_at=published,
                    summary=summary,
                    category=category,
                    broker_name=broker,
                    sentiment_hint=sentiment,
                )
            )
    except Exception as exc:
        logger.debug("RSS fetch failed for %s: %s", feed_cfg["url"], exc)
    return items


async def fetch_indian_rss_pool(force_refresh: bool = False) -> list[NewsItem]:
    """Fetch and cache all Moneycontrol & Economic Times RSS articles."""
    if not force_refresh and "pool" in _rss_pool_cache:
        return _rss_pool_cache["pool"]

    async with httpx.AsyncClient(headers=HTTP_HEADERS, follow_redirects=True) as client:
        tasks = [_fetch_single_rss(client, cfg) for cfg in RSS_FEEDS]
        results = await asyncio.gather(*tasks, return_exceptions=True)

    pool: list[NewsItem] = []
    seen_titles: set[str] = set()
    for res in results:
        if isinstance(res, list):
            for item in res:
                norm = re.sub(r"[^a-z0-9]", "", item.title.lower())[:70]
                if norm and norm not in seen_titles:
                    seen_titles.add(norm)
                    pool.append(item)

    _rss_pool_cache["pool"] = pool
    return pool


async def _fetch_google_news_web_search(client: httpx.AsyncClient, query: str, label: str = "Web News") -> list[NewsItem]:
    """Use Google News India RSS search for timely stock news & brokerage target calls."""
    url = f"https://news.google.com/rss/search?q={quote_plus(query)}&hl=en-IN&gl=IN&ceid=IN:en"
    items: list[NewsItem] = []
    try:
        resp = await client.get(url, timeout=8.0)
        if resp.status_code != 200 or not resp.text:
            return items
        parsed = feedparser.parse(resp.text)
        for entry in parsed.entries[:8]:
            raw_title = _clean_html(entry.get("title", ""))
            if not raw_title:
                continue
            # Google News appends " - Publisher Name"
            source_name = label
            title = raw_title
            if " - " in raw_title:
                parts = raw_title.rsplit(" - ", 1)
                if len(parts[1]) <= 40:
                    title, source_name = parts[0].strip(), parts[1].strip()
            summary = _clean_html(entry.get("summary", ""))[:220]
            link = entry.get("link", "")
            published = _parse_pub_date(entry.get("published"))
            category, broker, sentiment = _classify_item(title, summary, label)
            items.append(
                NewsItem(
                    title=title,
                    source=source_name,
                    url=link,
                    published_at=published,
                    summary=summary if summary.lower() != title.lower() else "",
                    category=category,
                    broker_name=broker,
                    sentiment_hint=sentiment,
                )
            )
    except Exception as exc:
        logger.debug("Google News web search failed for '%s': %s", query, exc)
    return items


async def _fetch_duckduckgo_web_search(client: httpx.AsyncClient, query: str) -> list[NewsItem]:
    """Supplementary DuckDuckGo HTML web search for brokerage calls & recent catalysts."""
    url = f"https://html.duckduckgo.com/html/?q={quote_plus(query)}"
    items: list[NewsItem] = []
    try:
        resp = await client.get(url, timeout=7.0)
        if resp.status_code != 200 or not resp.text:
            return items
        soup = BeautifulSoup(resp.text, "html.parser")
        for result in soup.select(".result")[:5]:
            a_tag = result.select_one("a.result__a")
            snippet_tag = result.select_one(".result__snippet")
            if not a_tag:
                continue
            title = _clean_html(a_tag.get_text(" ", strip=True))
            href = a_tag.get("href", "")
            summary = _clean_html(snippet_tag.get_text(" ", strip=True))[:240] if snippet_tag else ""
            if not title:
                continue
            category, broker, sentiment = _classify_item(title, summary, "Web Search")
            items.append(
                NewsItem(
                    title=title,
                    source="Web Search",
                    url=href,
                    published_at="Recent",
                    summary=summary,
                    category=category,
                    broker_name=broker,
                    sentiment_hint=sentiment,
                )
            )
    except Exception as exc:
        logger.debug("DuckDuckGo search failed for '%s': %s", query, exc)
    return items


def _build_search_terms(symbol: str, company_name: Optional[str] = None) -> tuple[str, list[str]]:
    meta = NSE_SWING_UNIVERSE.get(symbol.upper(), {})
    name = company_name or str(meta.get("name", symbol))
    # Strip generic corporate suffixes for matching
    short_name = re.sub(
        r"\b(Limited|Ltd\.?|Industries|India|Company|Corporation|Corp\.?|Enterprises|Holdings)\b",
        "",
        name,
        flags=re.IGNORECASE,
    ).strip()
    aliases: list[str] = [symbol.upper()]
    if short_name and len(short_name) >= 3:
        aliases.append(short_name)
    for a in meta.get("aliases", []):
        if a not in aliases:
            aliases.append(str(a))
    return name, aliases


def _matches_stock(item: NewsItem, aliases: list[str]) -> bool:
    # Match against headline title so passing competitor mentions in RSS summaries don't leak in
    haystack = item.title.lower()
    for alias in aliases:
        a = alias.lower().strip()
        if not a:
            continue
        if len(a) <= 4:
            if re.search(rf"\b{re.escape(a)}\b", haystack):
                return True
        else:
            if a in haystack:
                return True
    return False


async def fetch_stock_news_and_catalysts(
    symbol: str,
    company_name: Optional[str] = None,
    max_items: int = 8,
    force_refresh: bool = False,
) -> list[NewsItem]:
    """Gather recent news & brokerage calls from Moneycontrol/ET RSS + Web Search for a stock."""
    clean_sym = symbol.upper().replace(".NS", "")
    cache_key = f"news:{clean_sym}"
    if not force_refresh and cache_key in _stock_news_cache:
        return _stock_news_cache[cache_key][:max_items]

    resolved_name, aliases = _build_search_terms(clean_sym, company_name)
    primary_term = aliases[1] if len(aliases) > 1 else resolved_name

    # 1. Match against cached Moneycontrol + Economic Times RSS pool
    rss_pool = await fetch_indian_rss_pool(force_refresh=False)
    rss_matches = [item for item in rss_pool if _matches_stock(item, aliases)]

    # 2. Run concurrent targeted web searches (recent stock news + brokerage calls)
    news_query = f'"{primary_term}" OR "{clean_sym}" NSE share price news when:7d'
    brokerage_query = f'"{primary_term}" OR "{clean_sym}" brokerage target price buy sell upgrade when:14d'
    ddg_query = f"{primary_term} {clean_sym} NSE stock brokerage target news"

    async with httpx.AsyncClient(headers=HTTP_HEADERS, follow_redirects=True) as client:
        web_results = await asyncio.gather(
            _fetch_google_news_web_search(client, news_query, label="Web News"),
            _fetch_google_news_web_search(client, brokerage_query, label="Brokerage Search"),
            _fetch_duckduckgo_web_search(client, ddg_query),
            return_exceptions=True,
        )

    combined: list[NewsItem] = list(rss_matches)
    for res in web_results:
        if isinstance(res, list):
            combined.extend(res)

    # Deduplicate and prioritize brokerage calls + Moneycontrol/ET sources
    deduped: list[NewsItem] = []
    seen: set[str] = set()
    for item in combined:
        key = re.sub(r"[^a-z0-9]", "", item.title.lower())[:65]
        if not key or key in seen:
            continue
        seen.add(key)
        deduped.append(item)

    def _priority(it: NewsItem) -> tuple[int, int]:
        is_mc_et = 1 if ("moneycontrol" in it.source.lower() or "economic times" in it.source.lower()) else 0
        is_brok = 1 if it.category == "brokerage_call" else 0
        return (is_brok, is_mc_et)

    deduped.sort(key=_priority, reverse=True)
    _stock_news_cache[cache_key] = deduped
    return deduped[:max_items]

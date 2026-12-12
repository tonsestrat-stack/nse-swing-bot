from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from pathlib import Path

from cachetools import TTLCache
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import NSE_SWING_UNIVERSE, settings
from app.models import (
    ExpertRadarResponse,
    GlobalMacroOutlook,
    HealthResponse,
    IpoCornerResponse,
    NiftyMarketRegime,
    StockAnalysisResponse,
    SwingPick,
    SwingPicksResponse,
    UniverseSymbol,
)
from app.services.expert_radar import fetch_global_macro_outlook, get_expert_radar_picks
from app.services.gemini_agent import is_gemini_configured, verify_with_gemini
from app.services.ipo_service import get_ipo_corner
from app.services.market_data import (
    fetch_basic_financials,
    fetch_stock_technicals,
    get_nifty_regime,
    screen_swing_universe,
)
from app.services.news_fetcher import fetch_indian_rss_pool, fetch_stock_news_and_catalysts

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger(__name__)

app = FastAPI(
    title="NSE Swing Pulse — Indian Stock Market Swing Trading API",
    description="1-to-7 day NSE swing trading dashboard targeting 3%–6% upside with Nifty 50 guardrails and Gemini AI verification.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_origin_regex=r"^https://([a-zA-Z0-9-]+\.)*(ai\.studio|aistudio\.google\.com|run\.app|scf\.usercontent\.goog|googleusercontent\.com)$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

_picks_cache: TTLCache = TTLCache(maxsize=4, ttl=settings.PICKS_CACHE_TTL)


@app.get("/api/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    return HealthResponse(
        status="ok",
        gemini_enabled=is_gemini_configured(),
        gemini_model=settings.GEMINI_MODEL,
        universe_size=len(NSE_SWING_UNIVERSE),
        timestamp=datetime.now(timezone.utc).isoformat(),
    )


@app.get("/api/universe", response_model=list[UniverseSymbol])
async def get_universe() -> list[UniverseSymbol]:
    return [
        UniverseSymbol(symbol=sym, name=str(meta["name"]), sector=str(meta["sector"]))
        for sym, meta in NSE_SWING_UNIVERSE.items()
    ]


@app.get("/api/market-regime", response_model=NiftyMarketRegime)
async def market_regime(refresh: bool = Query(default=False)) -> NiftyMarketRegime:
    try:
        return await asyncio.to_thread(get_nifty_regime, refresh)
    except Exception as exc:
        logger.exception("Failed to fetch Nifty 50 market regime")
        raise HTTPException(status_code=503, detail=f"Failed to fetch Nifty 50 data: {exc}") from exc


async def _evaluate_candidate(cand: dict, regime: NiftyMarketRegime, force_refresh: bool) -> SwingPick:
    news = await fetch_stock_news_and_catalysts(
        symbol=cand["symbol"],
        company_name=cand["company_name"],
        max_items=6,
        force_refresh=force_refresh,
    )
    verification = await asyncio.to_thread(
        verify_with_gemini,
        cand["symbol"],
        cand["company_name"],
        cand["sector"],
        cand["technicals"],
        news,
        regime,
        None,
        "swing_pick",
    )
    return SwingPick(
        symbol=cand["symbol"],
        ticker=cand["ticker"],
        company_name=cand["company_name"],
        sector=cand["sector"],
        technicals=cand["technicals"],
        verification=verification,
        news=news,
        sparkline=cand["sparkline"],
        updated_at=datetime.now(timezone.utc).isoformat(),
    )


@app.get("/api/picks", response_model=SwingPicksResponse)
async def get_top_swing_picks(
    limit: int = Query(default=6, ge=1, le=12),
    refresh: bool = Query(default=False),
) -> SwingPicksResponse:
    cache_key = f"picks:{limit}"
    if not refresh and cache_key in _picks_cache:
        return _picks_cache[cache_key]

    try:
        # Fetch Nifty 50 regime, pre-screen NSE universe, and warm RSS pool concurrently
        regime_task = asyncio.to_thread(get_nifty_regime, refresh)
        screen_task = asyncio.to_thread(screen_swing_universe, max(limit + 2, 8))
        rss_task = fetch_indian_rss_pool(force_refresh=refresh)

        regime, (candidates, scanned_count), _ = await asyncio.gather(regime_task, screen_task, rss_task)
    except Exception as exc:
        logger.exception("Failed while screening NSE swing universe")
        raise HTTPException(status_code=503, detail=f"Market scan error: {exc}") from exc

    if not candidates:
        raise HTTPException(status_code=503, detail="No NSE symbols returned valid OHLCV data.")

    evaluated = await asyncio.gather(
        *[_evaluate_candidate(cand, regime, refresh) for cand in candidates],
        return_exceptions=True,
    )

    picks: list[SwingPick] = [item for item in evaluated if isinstance(item, SwingPick)]
    # Sort validated picks by confidence score and BUY preference
    picks.sort(
        key=lambda p: (
            1 if p.verification.outlook == "BUY" else 0,
            p.verification.confidence_score,
            p.technicals.relative_volume,
        ),
        reverse=True,
    )

    response = SwingPicksResponse(
        market_regime=regime,
        picks=picks[:limit],
        scanned_count=scanned_count,
        gemini_enabled=is_gemini_configured(),
        generated_at=datetime.now(timezone.utc).isoformat(),
    )
    _picks_cache[cache_key] = response
    return response


@app.get("/api/analyze/{symbol}", response_model=StockAnalysisResponse)
async def analyze_stock(
    symbol: str,
    refresh: bool = Query(default=False),
) -> StockAnalysisResponse:
    if not symbol or not symbol.strip():
        raise HTTPException(status_code=400, detail="Stock symbol is required.")

    try:
        regime_task = asyncio.to_thread(get_nifty_regime, False)
        tech_task = asyncio.to_thread(fetch_stock_technicals, symbol, refresh)
        fin_task = asyncio.to_thread(fetch_basic_financials, symbol)
        regime, (base_sym, ticker, technicals, history), financials = await asyncio.gather(
            regime_task, tech_task, fin_task
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Failed analyzing symbol %s", symbol)
        raise HTTPException(status_code=503, detail=f"Unable to analyze '{symbol}': {exc}") from exc

    news = await fetch_stock_news_and_catalysts(
        symbol=base_sym,
        company_name=financials.company_name,
        max_items=8,
        force_refresh=refresh,
    )

    verification = await asyncio.to_thread(
        verify_with_gemini,
        base_sym,
        financials.company_name,
        financials.sector,
        technicals,
        news,
        regime,
        financials,
        "analyzer",
    )

    return StockAnalysisResponse(
        symbol=base_sym,
        ticker=ticker,
        market_regime=regime,
        financials=financials,
        technicals=technicals,
        verification=verification,
        news=news,
        history=history,
        analyzed_at=datetime.now(timezone.utc).isoformat(),
    )


@app.get("/api/global-outlook", response_model=GlobalMacroOutlook)
async def global_outlook(refresh: bool = Query(default=False)) -> GlobalMacroOutlook:
    try:
        return await asyncio.to_thread(fetch_global_macro_outlook, refresh)
    except Exception as exc:
        logger.exception("Failed to fetch global macro outlook")
        raise HTTPException(status_code=503, detail=f"Failed to fetch global macro outlook: {exc}") from exc


@app.get("/api/expert-radar", response_model=ExpertRadarResponse)
async def expert_radar(
    limit: int = Query(default=6, ge=1, le=10),
    refresh: bool = Query(default=False),
) -> ExpertRadarResponse:
    try:
        return await get_expert_radar_picks(limit=limit, force_refresh=refresh)
    except Exception as exc:
        logger.exception("Failed to generate Expert & News Radar picks")
        raise HTTPException(status_code=503, detail=f"Expert Radar scan failed: {exc}") from exc


@app.get("/api/ipo-corner", response_model=IpoCornerResponse)
async def ipo_corner(refresh: bool = Query(default=False)) -> IpoCornerResponse:
    try:
        return await get_ipo_corner(force_refresh=refresh)
    except Exception as exc:
        logger.exception("Failed to load IPO Corner")
        raise HTTPException(status_code=503, detail=f"IPO Corner failed: {exc}") from exc


# Serve built React frontend in production (single-container deployment for Cloud Run / Render)
_FRONTEND_DIST = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
if _FRONTEND_DIST.is_dir():
    _ASSETS_DIR = _FRONTEND_DIST / "assets"
    if _ASSETS_DIR.is_dir():
        app.mount("/assets", StaticFiles(directory=str(_ASSETS_DIR)), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def serve_spa(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Not found")
        candidate = (_FRONTEND_DIST / full_path).resolve()
        if full_path and candidate.is_file() and candidate.is_relative_to(_FRONTEND_DIST.resolve()):
            return FileResponse(str(candidate))
        return FileResponse(str(_FRONTEND_DIST / "index.html"))

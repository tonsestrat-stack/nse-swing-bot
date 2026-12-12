from typing import Literal, Optional
from pydantic import BaseModel, Field


class PricePoint(BaseModel):
    date: str
    open: float
    high: float
    low: float
    close: float
    volume: int
    ema20: Optional[float] = None
    ema50: Optional[float] = None


class NiftyMarketRegime(BaseModel):
    symbol: str = "^NSEI"
    name: str = "NIFTY 50"
    last_price: float
    change_pct: float
    five_day_change_pct: float
    ema20: float
    ema50: float
    rsi14: float
    regime: Literal["BULLISH", "NEUTRAL", "WEAK"]
    is_weak: bool
    trend_summary: str
    guardrail_message: str
    updated_at: str
    history: list[PricePoint] = Field(default_factory=list)


class TechnicalIndicators(BaseModel):
    last_price: float
    prev_close: float
    change_pct: float
    five_day_return_pct: float
    twenty_day_return_pct: float
    ema20: float
    ema50: float
    ema_trend: Literal["BULLISH_STACK", "RECOVERY", "CONSOLIDATION", "BEARISH_STACK"]
    price_vs_ema20_pct: float
    price_vs_ema50_pct: float
    rsi14: float
    rsi_zone: Literal["OVERSOLD", "NEUTRAL", "BULLISH_MOMENTUM", "OVERBOUGHT"]
    atr14: float
    atr_pct: float
    volume: int
    avg_volume_20d: int
    relative_volume: float
    recent_swing_low: float
    recent_swing_high: float
    setup_score: float


class NewsItem(BaseModel):
    title: str
    source: str
    url: str
    published_at: str
    summary: str = ""
    category: Literal["brokerage_call", "news"] = "news"
    broker_name: Optional[str] = None
    sentiment_hint: Literal["BULLISH", "NEUTRAL", "BEARISH"] = "NEUTRAL"


class TradePlan(BaseModel):
    action: Literal["BUY", "HOLD", "SELL"]
    entry_price: float
    stop_loss: float
    target_price: float
    expected_upside_pct: float
    stop_loss_risk_pct: float
    risk_reward_ratio: float
    holding_horizon: str = "2–6 trading days"
    stop_loss_invalidation: str


class VerificationResult(BaseModel):
    outlook: Literal["BUY", "HOLD", "SELL"]
    confidence_score: int = Field(ge=0, le=100)
    news_sentiment: Literal["BULLISH", "NEUTRAL", "BEARISH"]
    technical_alignment: Literal["ALIGNED", "MIXED", "DIVERGENT"]
    verification_engine: str
    verification_summary: str
    catalysts: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    trade_plan: TradePlan
    flagged_weak_market: bool = False
    market_warning: Optional[str] = None


class BasicFinancials(BaseModel):
    company_name: str
    sector: str = "N/A"
    industry: str = "N/A"
    market_cap_cr: Optional[float] = None
    trailing_pe: Optional[float] = None
    forward_pe: Optional[float] = None
    price_to_book: Optional[float] = None
    roe_pct: Optional[float] = None
    profit_margin_pct: Optional[float] = None
    revenue_growth_pct: Optional[float] = None
    debt_to_equity: Optional[float] = None
    dividend_yield_pct: Optional[float] = None
    week52_high: Optional[float] = None
    week52_low: Optional[float] = None
    book_value: Optional[float] = None


class SwingPick(BaseModel):
    symbol: str
    ticker: str
    company_name: str
    sector: str
    technicals: TechnicalIndicators
    verification: VerificationResult
    news: list[NewsItem] = Field(default_factory=list)
    sparkline: list[PricePoint] = Field(default_factory=list)
    updated_at: str


class SwingPicksResponse(BaseModel):
    market_regime: NiftyMarketRegime
    picks: list[SwingPick]
    scanned_count: int
    gemini_enabled: bool
    generated_at: str


class StockAnalysisResponse(BaseModel):
    symbol: str
    ticker: str
    market_regime: NiftyMarketRegime
    financials: BasicFinancials
    technicals: TechnicalIndicators
    verification: VerificationResult
    news: list[NewsItem] = Field(default_factory=list)
    history: list[PricePoint] = Field(default_factory=list)
    analyzed_at: str


class UniverseSymbol(BaseModel):
    symbol: str
    name: str
    sector: str


class HealthResponse(BaseModel):
    status: str
    gemini_enabled: bool
    gemini_model: str
    universe_size: int
    timestamp: str


class GlobalCue(BaseModel):
    symbol: str
    name: str
    region: str
    last_price: float
    change_pct: float
    unit: str = "pts"
    signal: Literal["POSITIVE", "NEUTRAL", "NEGATIVE"] = "NEUTRAL"


class GlobalMacroOutlook(BaseModel):
    stance: Literal["RISK_ON", "MIXED", "RISK_OFF"]
    summary: str
    cues: list[GlobalCue] = Field(default_factory=list)
    updated_at: str


class ExpertRadarPick(BaseModel):
    symbol: str
    ticker: str
    company_name: str
    sector: str
    discovery_source: str
    discovery_reason: str
    broker_mentions: list[str] = Field(default_factory=list)
    fundamental_rating: Literal["STRONG", "MODERATE", "CAUTIOUS"]
    fundamental_summary: str
    global_macro_fit: str
    financials: BasicFinancials
    technicals: TechnicalIndicators
    verification: VerificationResult
    news: list[NewsItem] = Field(default_factory=list)
    sparkline: list[PricePoint] = Field(default_factory=list)
    updated_at: str


class ExpertRadarResponse(BaseModel):
    market_regime: NiftyMarketRegime
    global_outlook: GlobalMacroOutlook
    picks: list[ExpertRadarPick]
    headlines_scanned: int
    candidates_discovered: int
    gemini_enabled: bool
    generated_at: str


class IpoEntry(BaseModel):
    company_name: str
    segment: Literal["MAINBOARD", "SME"] = "MAINBOARD"
    status: Literal["OPEN", "UPCOMING", "LISTED_RECENTLY", "WATCHLIST"] = "UPCOMING"
    price_band: Optional[str] = None
    issue_size: Optional[str] = None
    subscription_or_gmp_buzz: Optional[str] = None
    listing_outlook: Literal["POSITIVE", "NEUTRAL", "CAUTIOUS"] = "NEUTRAL"
    summary: str
    key_positives: list[str] = Field(default_factory=list)
    key_risks: list[str] = Field(default_factory=list)
    source: str
    url: str
    published_at: str


class IpoCornerResponse(BaseModel):
    market_regime: NiftyMarketRegime
    global_outlook: GlobalMacroOutlook
    ipo_environment_note: str
    featured_ipos: list[IpoEntry] = Field(default_factory=list)
    ipo_news_feed: list[NewsItem] = Field(default_factory=list)
    gemini_enabled: bool
    generated_at: str

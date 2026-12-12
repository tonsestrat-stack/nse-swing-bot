import React, { useEffect, useMemo, useState } from 'react'
import {
  AlertCircle,
  AlertTriangle,
  BarChart3,
  BrainCircuit,
  Building2,
  ExternalLink,
  Newspaper,
  RefreshCw,
  Search,
  ShieldAlert,
  Sparkles,
  Target,
  TrendingDown,
  TrendingUp,
} from 'lucide-react'
import {
  ResponsiveContainer,
  ComposedChart,
  Area,
  Line,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  ReferenceLine,
} from 'recharts'
import { api, formatINR, formatPct } from '../api/client'

const QUICK_SYMBOLS = [
  'RELIANCE',
  'HDFCBANK',
  'TCS',
  'ICICIBANK',
  'SBIN',
  'INFY',
  'HAL',
  'BEL',
  'TRENT',
  'LT',
  'M&M',
  'SUNPHARMA',
]

function ChartTooltip({ active, payload, label }) {
  if (!active || !payload || !payload.length) return null
  const row = payload[0]?.payload
  if (!row) return null
  return (
    <div className="rounded-xl border border-slate-200 bg-white/95 p-3 shadow-lg text-xs font-mono space-y-1">
      <div className="font-semibold text-slate-800 border-b border-slate-200 pb-1">{label}</div>
      <div className="flex justify-between gap-4">
        <span className="text-slate-500">Close:</span>
        <span className="font-bold text-slate-900">{formatINR(row.close)}</span>
      </div>
      <div className="flex justify-between gap-4">
        <span className="text-slate-500">H / L:</span>
        <span className="text-slate-700">
          {formatINR(row.high)} / {formatINR(row.low)}
        </span>
      </div>
      {row.ema20 && (
        <div className="flex justify-between gap-4">
          <span className="text-sky-600">20 EMA:</span>
          <span className="text-sky-700 font-semibold">{formatINR(row.ema20)}</span>
        </div>
      )}
      {row.ema50 && (
        <div className="flex justify-between gap-4">
          <span className="text-amber-600">50 EMA:</span>
          <span className="text-amber-700 font-semibold">{formatINR(row.ema50)}</span>
        </div>
      )}
      <div className="flex justify-between gap-4">
        <span className="text-slate-500">Volume:</span>
        <span className="text-slate-700">{Number(row.volume).toLocaleString('en-IN')}</span>
      </div>
    </div>
  )
}

export default function StockAnalyzer({ initialSymbol, universe }) {
  const [query, setQuery] = useState(initialSymbol || 'RELIANCE')
  const [activeSymbol, setActiveSymbol] = useState(initialSymbol || 'RELIANCE')
  const [analysis, setAnalysis] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [newsFilter, setNewsFilter] = useState('all')
  const [showDropdown, setShowDropdown] = useState(false)

  const runAnalysis = async (sym, forceRefresh = false) => {
    const clean = (sym || '').trim().toUpperCase().replace(/\.NS$/i, '')
    if (!clean) return
    setActiveSymbol(clean)
    setQuery(clean)
    setShowDropdown(false)
    setLoading(true)
    setError(null)
    try {
      const result = await api.analyzeStock(clean, forceRefresh)
      setAnalysis(result)
    } catch (err) {
      setError(err.message || `Failed to analyze ${clean}`)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    if (initialSymbol) {
      runAnalysis(initialSymbol, false)
    } else if (!analysis) {
      runAnalysis('RELIANCE', false)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [initialSymbol])

  const suggestions = useMemo(() => {
    const q = query.trim().toLowerCase()
    if (!q || !universe?.length) return []
    return universe
      .filter(
        (u) =>
          u.symbol.toLowerCase().includes(q) ||
          u.name.toLowerCase().includes(q) ||
          u.sector.toLowerCase().includes(q)
      )
      .slice(0, 6)
  }, [query, universe])

  const filteredNews = useMemo(() => {
    if (!analysis?.news) return []
    if (newsFilter === 'brokerage') {
      return analysis.news.filter((n) => n.category === 'brokerage_call')
    }
    if (newsFilter === 'news') {
      return analysis.news.filter((n) => n.category === 'news')
    }
    return analysis.news
  }, [analysis, newsFilter])

  const handleSubmit = (e) => {
    e.preventDefault()
    runAnalysis(query, false)
  }

  const outlookBanner = (outlook) => {
    if (outlook === 'BUY') {
      return {
        badge: 'bg-emerald-600 text-white',
        ring: 'border-emerald-200 bg-gradient-to-br from-emerald-50/50 via-white to-white',
        label: '1-WEEK OUTLOOK: BUY',
      }
    }
    if (outlook === 'SELL') {
      return {
        badge: 'bg-rose-600 text-white',
        ring: 'border-rose-200 bg-gradient-to-br from-rose-50/50 via-white to-white',
        label: '1-WEEK OUTLOOK: SELL',
      }
    }
    return {
      badge: 'bg-amber-500 text-white',
      ring: 'border-amber-200 bg-gradient-to-br from-amber-50/50 via-white to-white',
      label: '1-WEEK OUTLOOK: HOLD',
    }
  }

  const chartDomain = useMemo(() => {
    if (!analysis?.history?.length) return ['auto', 'auto']
    const prices = analysis.history.flatMap((h) => [h.low, h.high])
    if (analysis.verification?.trade_plan) {
      prices.push(
        analysis.verification.trade_plan.stop_loss,
        analysis.verification.trade_plan.target_price
      )
    }
    const min = Math.min(...prices)
    const max = Math.max(...prices)
    const pad = (max - min) * 0.06
    return [Math.floor(min - pad), Math.ceil(max + pad)]
  }, [analysis])

  return (
    <div className="space-y-6">
      {/* Search Bar & Quick-Pick Symbols */}
      <div className="rounded-2xl border border-slate-200/90 bg-white p-5 shadow-sm shadow-slate-200/60">
        <form onSubmit={handleSubmit} className="relative flex flex-col sm:flex-row gap-3">
          <div className="relative flex-1">
            <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
            <input
              type="text"
              value={query}
              onFocus={() => setShowDropdown(true)}
              onBlur={() => setTimeout(() => setShowDropdown(false), 180)}
              onChange={(e) => {
                setQuery(e.target.value.toUpperCase())
                setShowDropdown(true)
              }}
              placeholder="Enter any NSE stock symbol (e.g., RELIANCE, TATAMOTORS, HAL, ZOMATO, TRENT)..."
              className="w-full rounded-xl border border-slate-200 bg-slate-50 pl-10 pr-20 py-3 text-sm font-mono text-slate-900 placeholder:text-slate-400 focus:bg-white focus:border-emerald-500 focus:outline-none focus:ring-2 focus:ring-emerald-500/15"
            />
            <span className="absolute right-3 top-1/2 -translate-y-1/2 rounded bg-slate-200/80 px-2 py-0.5 text-[10px] font-mono text-slate-600">
              .NS
            </span>

            {showDropdown && suggestions.length > 0 && (
              <div className="absolute z-20 mt-1.5 w-full rounded-xl border border-slate-200 bg-white shadow-xl overflow-hidden">
                {suggestions.map((s) => (
                  <button
                    key={s.symbol}
                    type="button"
                    onMouseDown={() => runAnalysis(s.symbol, false)}
                    className="w-full px-4 py-2.5 text-left hover:bg-slate-50 flex items-center justify-between text-xs border-b border-slate-100 last:border-b-0"
                  >
                    <div>
                      <span className="font-mono font-bold text-slate-900">{s.symbol}</span>
                      <span className="ml-2 text-slate-600">{s.name}</span>
                    </div>
                    <span className="text-[10px] text-slate-400">{s.sector}</span>
                  </button>
                ))}
              </div>
            )}
          </div>

          <button
            type="submit"
            disabled={loading}
            className="inline-flex items-center justify-center gap-2 rounded-xl bg-emerald-600 hover:bg-emerald-700 disabled:opacity-50 px-6 py-3 text-sm font-semibold text-white shadow-sm transition-colors shrink-0"
          >
            {loading ? (
              <>
                <RefreshCw className="w-4 h-4 animate-spin" />
                Analyzing...
              </>
            ) : (
              <>
                <Sparkles className="w-4 h-4" />
                Analyze 1-Week Outlook
              </>
            )}
          </button>
        </form>

        {/* Quick NSE chips */}
        <div className="mt-3.5 flex flex-wrap items-center gap-1.5">
          <span className="text-[11px] text-slate-500 mr-1">Popular NSE:</span>
          {QUICK_SYMBOLS.map((sym) => (
            <button
              key={sym}
              type="button"
              onClick={() => runAnalysis(sym, false)}
              className={`rounded-lg px-2.5 py-1 text-[11px] font-mono font-medium transition-colors border ${
                activeSymbol === sym
                  ? 'border-emerald-300 bg-emerald-50 text-emerald-700'
                  : 'border-slate-200 bg-slate-50 text-slate-600 hover:bg-slate-100 hover:text-slate-900'
              }`}
            >
              {sym}
            </button>
          ))}
        </div>
      </div>

      {/* Error State */}
      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 flex items-start gap-3 text-sm text-rose-800">
          <AlertCircle className="w-5 h-5 text-rose-600 shrink-0 mt-0.5" />
          <div>
            <div className="font-semibold text-rose-900">Symbol Analysis Failed</div>
            <p className="mt-0.5 text-xs text-rose-700">{error}</p>
          </div>
        </div>
      )}

      {/* Loading Skeleton */}
      {loading && (
        <div className="space-y-4 animate-pulse">
          <div className="h-44 rounded-2xl border border-slate-200 bg-white shadow-sm" />
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
            <div className="lg:col-span-2 h-80 rounded-2xl border border-slate-200 bg-white shadow-sm" />
            <div className="h-80 rounded-2xl border border-slate-200 bg-white shadow-sm" />
          </div>
        </div>
      )}

      {/* Full Analysis Results */}
      {!loading && analysis && (
        <div className="space-y-6">
          {/* Hero 1-Week Outlook + Trade Plan & Stop-Loss Invalidation */}
          {(() => {
            const { technicals, verification, financials } = analysis
            const { trade_plan } = verification
            const style = outlookBanner(verification.outlook)
            const isUp = technicals.change_pct >= 0

            return (
              <div className={`rounded-2xl border ${style.ring} p-5 sm:p-6 shadow-sm shadow-slate-200/60 space-y-5`}>
                {/* Weak Market Guardrail Flag */}
                {verification.flagged_weak_market && (
                  <div className="flex items-center gap-2.5 rounded-xl bg-rose-50 border border-rose-200 px-4 py-2.5 text-xs font-semibold text-rose-700">
                    <AlertTriangle className="w-4 h-4 text-rose-600 shrink-0" />
                    <span>{verification.market_warning}</span>
                  </div>
                )}

                <div className="flex flex-col xl:flex-row xl:items-start xl:justify-between gap-6">
                  {/* Left: Identity & Price */}
                  <div className="space-y-2">
                    <div className="flex flex-wrap items-center gap-2.5">
                      <span className={`rounded-lg px-3 py-1 text-xs font-extrabold tracking-wider shadow-sm ${style.badge}`}>
                        {style.label}
                      </span>
                      <span className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-mono font-semibold text-slate-700">
                        Confidence: {verification.confidence_score}/100
                      </span>
                      <span className="rounded-lg border border-sky-200 bg-sky-50 px-2.5 py-1 text-xs font-medium text-sky-700">
                        News: {verification.news_sentiment} · Tech: {verification.technical_alignment}
                      </span>
                    </div>

                    <div className="pt-1">
                      <div className="flex items-baseline gap-2.5 flex-wrap">
                        <h2 className="text-2xl sm:text-3xl font-extrabold text-slate-900 tracking-tight">
                          {analysis.symbol}
                        </h2>
                        <span className="text-sm text-slate-600">{financials.company_name}</span>
                      </div>
                      <p className="text-xs text-slate-500">
                        {analysis.ticker} · {financials.sector} · {financials.industry}
                      </p>
                    </div>

                    <div className="flex items-baseline gap-3 pt-1">
                      <span className="text-3xl font-bold font-mono tabular-nums text-slate-900">
                        {formatINR(technicals.last_price)}
                      </span>
                      <span
                        className={`inline-flex items-center gap-1 text-sm font-bold font-mono tabular-nums ${
                          isUp ? 'text-emerald-600' : 'text-rose-600'
                        }`}
                      >
                        {isUp ? <TrendingUp className="w-4 h-4" /> : <TrendingDown className="w-4 h-4" />}
                        {formatPct(technicals.change_pct)}
                      </span>
                      <span className="text-xs font-mono text-slate-500">
                        5D: <span className={technicals.five_day_return_pct >= 0 ? 'text-emerald-600 font-medium' : 'text-rose-600 font-medium'}>{formatPct(technicals.five_day_return_pct)}</span>
                      </span>
                      <span className="text-xs font-mono text-slate-500">
                        20D: <span className={technicals.twenty_day_return_pct >= 0 ? 'text-emerald-600 font-medium' : 'text-rose-600 font-medium'}>{formatPct(technicals.twenty_day_return_pct)}</span>
                      </span>
                    </div>
                  </div>

                  {/* Right: Actionable Entry / Target / Stop-Loss Invalidation Panel */}
                  <div className="xl:w-[460px] rounded-xl border border-slate-200 bg-slate-50/90 p-4 space-y-3">
                    <div className="flex items-center justify-between text-[11px]">
                      <span className="font-semibold uppercase tracking-wider text-slate-500">
                        1–7 Day Swing Levels ({trade_plan.holding_horizon})
                      </span>
                      <span className="font-mono font-bold text-slate-900">
                        R:R 1 : {trade_plan.risk_reward_ratio.toFixed(2)}
                      </span>
                    </div>

                    <div className="grid grid-cols-3 gap-2.5 text-center">
                      <div className="rounded-lg bg-white border border-slate-200 py-2 px-2">
                        <div className="text-[10px] uppercase text-slate-500">Entry</div>
                        <div className="mt-0.5 text-base font-bold font-mono tabular-nums text-sky-700">
                          {formatINR(trade_plan.entry_price)}
                        </div>
                      </div>
                      <div className="rounded-lg bg-emerald-50/80 border border-emerald-200 py-2 px-2">
                        <div className="text-[10px] uppercase text-emerald-700 flex items-center justify-center gap-1">
                          <Target className="w-3 h-3" /> Target
                        </div>
                        <div className="mt-0.5 text-base font-bold font-mono tabular-nums text-emerald-700">
                          {formatINR(trade_plan.target_price)}
                        </div>
                        <div className="text-[10px] font-mono font-semibold text-emerald-600">
                          {trade_plan.action === 'SELL' ? '-' : '+'}
                          {trade_plan.expected_upside_pct.toFixed(2)}%
                        </div>
                      </div>
                      <div className="rounded-lg bg-rose-50/80 border border-rose-200 py-2 px-2">
                        <div className="text-[10px] uppercase text-rose-700">Stop-Loss</div>
                        <div className="mt-0.5 text-base font-bold font-mono tabular-nums text-rose-700">
                          {formatINR(trade_plan.stop_loss)}
                        </div>
                        <div className="text-[10px] font-mono font-semibold text-rose-600">
                          {trade_plan.action === 'SELL' ? '+' : '-'}
                          {trade_plan.stop_loss_risk_pct.toFixed(2)}%
                        </div>
                      </div>
                    </div>

                    {/* Explicit Stop-Loss Invalidation Box */}
                    <div className="rounded-lg border border-rose-200 bg-rose-50/90 px-3 py-2">
                      <div className="flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-rose-700">
                        <ShieldAlert className="w-3.5 h-3.5 text-rose-600" />
                        Stop-Loss Invalidation Trigger
                      </div>
                      <p className="mt-1 text-xs text-rose-900/90 leading-snug">
                        {trade_plan.stop_loss_invalidation}
                      </p>
                    </div>
                  </div>
                </div>
              </div>
            )
          })()}

          {/* Middle Grid: Interactive Price + EMA Chart (2/3) & Gemini Cross-Check Card (1/3) */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            {/* Price & 20/50 EMA Chart */}
            <div className="lg:col-span-2 rounded-2xl border border-slate-200/90 bg-white p-5 shadow-sm shadow-slate-200/50">
              <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
                <div className="flex items-center gap-2">
                  <BarChart3 className="w-4 h-4 text-emerald-600" />
                  <h3 className="text-sm font-bold text-slate-900">
                    60-Day Price Action, 20/50 EMA & Swing Levels
                  </h3>
                </div>
                <div className="flex flex-wrap items-center gap-3 text-[11px] font-mono">
                  <span className="inline-flex items-center gap-1.5 text-slate-600">
                    <span className="w-2.5 h-0.5 bg-emerald-600 inline-block" /> Close
                  </span>
                  <span className="inline-flex items-center gap-1.5 text-sky-700">
                    <span className="w-2.5 h-0.5 bg-sky-600 inline-block" /> 20 EMA
                  </span>
                  <span className="inline-flex items-center gap-1.5 text-amber-700">
                    <span className="w-2.5 h-0.5 bg-amber-600 inline-block" /> 50 EMA
                  </span>
                  <span className="inline-flex items-center gap-1.5 text-rose-700">
                    <span className="w-2.5 h-0.5 bg-rose-600 inline-block" /> SL
                  </span>
                </div>
              </div>

              <div className="h-[320px] w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <ComposedChart data={analysis.history} margin={{ top: 8, right: 12, left: 4, bottom: 0 }}>
                    <defs>
                      <linearGradient id="priceFill" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="0%" stopColor="#10b981" stopOpacity={0.18} />
                        <stop offset="100%" stopColor="#10b981" stopOpacity={0.0} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid stroke="#e2e8f0" strokeDasharray="3 3" vertical={false} />
                    <XAxis
                      dataKey="date"
                      tick={{ fill: '#64748b', fontSize: 10 }}
                      tickFormatter={(d) => d.slice(5)}
                      minTickGap={24}
                      axisLine={{ stroke: '#cbd5e1' }}
                      tickLine={false}
                    />
                    <YAxis
                      yAxisId="price"
                      domain={chartDomain}
                      tick={{ fill: '#64748b', fontSize: 11, fontFamily: 'JetBrains Mono' }}
                      tickFormatter={(v) => `₹${v}`}
                      width={68}
                      axisLine={false}
                      tickLine={false}
                    />
                    <YAxis yAxisId="vol" orientation="right" hide domain={[0, (max) => max * 4.5]} />
                    <Tooltip content={<ChartTooltip />} />
                    <Bar
                      yAxisId="vol"
                      dataKey="volume"
                      fill="#cbd5e1"
                      opacity={0.55}
                      radius={[2, 2, 0, 0]}
                      isAnimationActive={false}
                    />
                    <Area
                      yAxisId="price"
                      type="monotone"
                      dataKey="close"
                      stroke="#059669"
                      strokeWidth={2}
                      fill="url(#priceFill)"
                      isAnimationActive={false}
                    />
                    <Line
                      yAxisId="price"
                      type="monotone"
                      dataKey="ema20"
                      stroke="#0284c7"
                      strokeWidth={1.6}
                      dot={false}
                      isAnimationActive={false}
                    />
                    <Line
                      yAxisId="price"
                      type="monotone"
                      dataKey="ema50"
                      stroke="#d97706"
                      strokeWidth={1.6}
                      strokeDasharray="4 4"
                      dot={false}
                      isAnimationActive={false}
                    />
                    <ReferenceLine
                      yAxisId="price"
                      y={analysis.verification.trade_plan.target_price}
                      stroke="#059669"
                      strokeDasharray="3 3"
                      label={{
                        value: `Target ${formatINR(analysis.verification.trade_plan.target_price, 0)}`,
                        fill: '#047857',
                        fontSize: 10,
                        position: 'insideTopRight',
                      }}
                    />
                    <ReferenceLine
                      yAxisId="price"
                      y={analysis.verification.trade_plan.stop_loss}
                      stroke="#e11d48"
                      strokeDasharray="3 3"
                      label={{
                        value: `SL Invalidation ${formatINR(analysis.verification.trade_plan.stop_loss, 0)}`,
                        fill: '#be123c',
                        fontSize: 10,
                        position: 'insideBottomRight',
                      }}
                    />
                  </ComposedChart>
                </ResponsiveContainer>
              </div>
            </div>

            {/* Gemini Verification Synthesis */}
            <div className="rounded-2xl border border-slate-200/90 bg-white p-5 shadow-sm shadow-slate-200/50 flex flex-col gap-4">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <BrainCircuit className="w-4 h-4 text-sky-600" />
                  <h3 className="text-sm font-bold text-slate-900">Verification Agent</h3>
                </div>
                <span className="rounded-md bg-sky-50 border border-sky-200 px-2 py-0.5 text-[10px] font-mono text-sky-700 truncate max-w-[175px]">
                  {analysis.verification.verification_engine}
                </span>
              </div>

              <p className="text-xs leading-relaxed text-slate-700 bg-slate-50 border border-slate-200/80 rounded-xl p-3.5">
                {analysis.verification.verification_summary}
              </p>

              <div className="space-y-2">
                <div className="text-[11px] font-semibold uppercase tracking-wider text-emerald-700">
                  Bullish / Supporting Catalysts
                </div>
                <ul className="space-y-1.5">
                  {analysis.verification.catalysts.map((c, idx) => (
                    <li key={idx} className="flex items-start gap-2 text-xs text-slate-700 leading-snug">
                      <span className="mt-1.5 h-1.5 w-1.5 rounded-full bg-emerald-500 shrink-0" />
                      <span>{c}</span>
                    </li>
                  ))}
                </ul>
              </div>

              <div className="space-y-2 pt-2 border-t border-slate-200/80">
                <div className="text-[11px] font-semibold uppercase tracking-wider text-rose-700">
                  Key Risks & Watchouts
                </div>
                <ul className="space-y-1.5">
                  {analysis.verification.risks.map((r, idx) => (
                    <li key={idx} className="flex items-start gap-2 text-xs text-slate-700 leading-snug">
                      <span className="mt-1.5 h-1.5 w-1.5 rounded-full bg-rose-500 shrink-0" />
                      <span>{r}</span>
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          </div>

          {/* Technicals & Basic Financials Split */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Technicals Card */}
            <div className="rounded-2xl border border-slate-200/90 bg-white p-5 shadow-sm shadow-slate-200/50 space-y-4">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-bold text-slate-900">Technical Indicators (pandas-ta)</h3>
                <span className="rounded-md bg-slate-100 border border-slate-200 px-2.5 py-0.5 text-[11px] font-mono text-slate-700">
                  {analysis.technicals.ema_trend.replace('_', ' ')}
                </span>
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
                {[
                  {
                    label: '20 EMA',
                    val: formatINR(analysis.technicals.ema20),
                    sub: `${formatPct(analysis.technicals.price_vs_ema20_pct)} vs LTP`,
                    cls: 'text-sky-700',
                  },
                  {
                    label: '50 EMA',
                    val: formatINR(analysis.technicals.ema50),
                    sub: `${formatPct(analysis.technicals.price_vs_ema50_pct)} vs LTP`,
                    cls: 'text-amber-700',
                  },
                  {
                    label: 'RSI (14)',
                    val: analysis.technicals.rsi14.toFixed(1),
                    sub: analysis.technicals.rsi_zone.replace('_', ' '),
                    cls:
                      analysis.technicals.rsi14 > 70
                        ? 'text-rose-600'
                        : analysis.technicals.rsi14 >= 50
                          ? 'text-emerald-600'
                          : 'text-slate-800',
                  },
                  {
                    label: 'ATR (14)',
                    val: formatINR(analysis.technicals.atr14),
                    sub: `${analysis.technicals.atr_pct.toFixed(2)}% daily range`,
                    cls: 'text-slate-900',
                  },
                  {
                    label: 'Relative Volume',
                    val: `${analysis.technicals.relative_volume.toFixed(2)}×`,
                    sub: `20D Avg ${(analysis.technicals.avg_volume_20d / 1e5).toFixed(1)}L`,
                    cls: analysis.technicals.relative_volume >= 1.2 ? 'text-emerald-600' : 'text-slate-800',
                  },
                  {
                    label: '10D Swing Range',
                    val: `${formatINR(analysis.technicals.recent_swing_low, 0)}–${formatINR(analysis.technicals.recent_swing_high, 0)}`,
                    sub: `Score ${analysis.technicals.setup_score}/100`,
                    cls: 'text-slate-800',
                  },
                ].map((item) => (
                  <div
                    key={item.label}
                    className="rounded-xl border border-slate-200/80 bg-slate-50 p-3"
                  >
                    <div className="text-[10px] uppercase tracking-wider text-slate-500">{item.label}</div>
                    <div className={`mt-1 text-sm font-bold font-mono tabular-nums ${item.cls}`}>
                      {item.val}
                    </div>
                    <div className="mt-0.5 text-[10px] text-slate-500">{item.sub}</div>
                  </div>
                ))}
              </div>
            </div>

            {/* Basic Financials Card */}
            <div className="rounded-2xl border border-slate-200/90 bg-white p-5 shadow-sm shadow-slate-200/50 space-y-4">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <Building2 className="w-4 h-4 text-sky-600" />
                  <h3 className="text-sm font-bold text-slate-900">Basic Financials</h3>
                </div>
                <span className="text-[11px] text-slate-500">{analysis.financials.sector}</span>
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
                {[
                  {
                    label: 'Market Cap',
                    val: analysis.financials.market_cap_cr
                      ? `₹${Number(analysis.financials.market_cap_cr).toLocaleString('en-IN')} Cr`
                      : '—',
                  },
                  {
                    label: 'Trailing P/E',
                    val: analysis.financials.trailing_pe ? `${analysis.financials.trailing_pe}×` : '—',
                  },
                  {
                    label: 'Price / Book',
                    val: analysis.financials.price_to_book ? `${analysis.financials.price_to_book}×` : '—',
                  },
                  {
                    label: 'ROE',
                    val:
                      analysis.financials.roe_pct !== null
                        ? `${analysis.financials.roe_pct.toFixed(1)}%`
                        : '—',
                  },
                  {
                    label: 'Profit Margin',
                    val:
                      analysis.financials.profit_margin_pct !== null
                        ? `${analysis.financials.profit_margin_pct.toFixed(1)}%`
                        : '—',
                  },
                  {
                    label: 'Rev Growth (YoY)',
                    val:
                      analysis.financials.revenue_growth_pct !== null
                        ? formatPct(analysis.financials.revenue_growth_pct)
                        : '—',
                  },
                ].map((f) => (
                  <div key={f.label} className="rounded-xl border border-slate-200/80 bg-slate-50 p-3">
                    <div className="text-[10px] uppercase tracking-wider text-slate-500">{f.label}</div>
                    <div className="mt-1 text-sm font-bold font-mono tabular-nums text-slate-900">
                      {f.val}
                    </div>
                  </div>
                ))}
              </div>

              {/* 52-Week High/Low Range Bar */}
              {analysis.financials.week52_low && analysis.financials.week52_high && (
                <div className="rounded-xl border border-slate-200/80 bg-slate-50 p-3">
                  <div className="flex justify-between text-[11px] font-mono text-slate-600">
                    <span>52W Low: {formatINR(analysis.financials.week52_low)}</span>
                    <span>52W High: {formatINR(analysis.financials.week52_high)}</span>
                  </div>
                  <div className="mt-2 h-2 w-full rounded-full bg-slate-200 relative overflow-hidden">
                    <div
                      className="h-full rounded-full bg-gradient-to-r from-sky-500 to-emerald-500"
                      style={{
                        width: `${Math.min(
                          100,
                          Math.max(
                            4,
                            ((analysis.technicals.last_price - analysis.financials.week52_low) /
                              Math.max(
                                analysis.financials.week52_high - analysis.financials.week52_low,
                                1
                              )) *
                              100
                          )
                        )}%`,
                      }}
                    />
                  </div>
                </div>
              )}
            </div>
          </div>

          {/* Recent News & Brokerage Calls Feed */}
          <div className="rounded-2xl border border-slate-200/90 bg-white p-5 shadow-sm shadow-slate-200/50 space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
              <div className="flex items-center gap-2">
                <Newspaper className="w-4 h-4 text-sky-600" />
                <h3 className="text-sm font-bold text-slate-900">
                  Recent News & Brokerage Calls (Moneycontrol · Economic Times · Web Search)
                </h3>
              </div>
              <div className="flex items-center gap-1.5">
                {[
                  { id: 'all', label: `All (${analysis.news.length})` },
                  {
                    id: 'brokerage',
                    label: `Brokerage (${analysis.news.filter((n) => n.category === 'brokerage_call').length})`,
                  },
                  {
                    id: 'news',
                    label: `News (${analysis.news.filter((n) => n.category === 'news').length})`,
                  },
                ].map((tab) => (
                  <button
                    key={tab.id}
                    type="button"
                    onClick={() => setNewsFilter(tab.id)}
                    className={`rounded-lg px-2.5 py-1 text-xs font-medium transition-colors border ${
                      newsFilter === tab.id
                        ? 'border-sky-300 bg-sky-50 text-sky-700'
                        : 'border-slate-200 bg-slate-50 text-slate-600 hover:bg-slate-100 hover:text-slate-900'
                    }`}
                  >
                    {tab.label}
                  </button>
                ))}
              </div>
            </div>

            {filteredNews.length === 0 ? (
              <p className="text-xs text-slate-500 py-4 text-center">
                No recent items matched this filter for {analysis.symbol}.
              </p>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
                {filteredNews.map((item, idx) => (
                  <a
                    key={idx}
                    href={item.url || '#'}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="group rounded-xl border border-slate-200/80 bg-slate-50/70 hover:bg-white hover:border-slate-300 hover:shadow-sm p-3.5 transition-all flex flex-col justify-between gap-2"
                  >
                    <div>
                      <div className="flex flex-wrap items-center gap-1.5 mb-1.5">
                        {item.category === 'brokerage_call' && (
                          <span className="rounded bg-sky-50 border border-sky-200 px-1.5 py-0.5 text-[10px] font-bold text-sky-700 uppercase">
                            {item.broker_name || 'Brokerage Call'}
                          </span>
                        )}
                        <span
                          className={`rounded px-1.5 py-0.5 text-[10px] font-semibold ${
                            item.sentiment_hint === 'BULLISH'
                              ? 'bg-emerald-50 text-emerald-700 border border-emerald-200/80'
                              : item.sentiment_hint === 'BEARISH'
                                ? 'bg-rose-50 text-rose-700 border border-rose-200/80'
                                : 'bg-slate-200/70 text-slate-600'
                          }`}
                        >
                          {item.sentiment_hint}
                        </span>
                        <span className="text-[10px] text-slate-500 ml-auto">{item.published_at}</span>
                      </div>
                      <h4 className="text-xs font-semibold text-slate-900 group-hover:text-sky-700 transition-colors leading-snug">
                        {item.title}
                      </h4>
                      {item.summary && (
                        <p className="mt-1 text-[11px] text-slate-600 line-clamp-2 leading-relaxed">
                          {item.summary}
                        </p>
                      )}
                    </div>
                    <div className="flex items-center justify-between text-[10px] text-slate-500 pt-1.5 border-t border-slate-200/70">
                      <span>{item.source}</span>
                      <ExternalLink className="w-3 h-3 text-slate-400 group-hover:text-sky-600" />
                    </div>
                  </a>
                ))}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  )
}

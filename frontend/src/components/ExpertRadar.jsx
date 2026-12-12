import React, { useMemo, useState } from 'react'
import {
  AlertCircle,
  AlertTriangle,
  ArrowUpRight,
  Building2,
  ExternalLink,
  Filter,
  Globe2,
  Newspaper,
  Radar,
  RefreshCw,
  ShieldAlert,
  Sparkles,
  Target,
  TrendingDown,
  TrendingUp,
} from 'lucide-react'
import { ResponsiveContainer, LineChart, Line, YAxis } from 'recharts'
import { formatINR, formatPct } from '../api/client'

function ConfidenceRing({ score }) {
  const radius = 20
  const circumference = 2 * Math.PI * radius
  const offset = circumference - (Math.min(100, Math.max(0, score)) / 100) * circumference
  const color =
    score >= 75 ? '#059669' : score >= 58 ? '#0284c7' : score >= 45 ? '#d97706' : '#e11d48'

  return (
    <div className="relative inline-flex items-center justify-center w-12 h-12 shrink-0">
      <svg className="w-12 h-12 -rotate-90" viewBox="0 0 48 48">
        <circle cx="24" cy="24" r={radius} fill="none" stroke="#e2e8f0" strokeWidth="4" />
        <circle
          cx="24"
          cy="24"
          r={radius}
          fill="none"
          stroke={color}
          strokeWidth="4"
          strokeDasharray={circumference}
          strokeDashoffset={offset}
          strokeLinecap="round"
        />
      </svg>
      <span className="absolute text-xs font-bold font-mono tabular-nums text-slate-900">{score}</span>
    </div>
  )
}

function GlobalMacroStrip({ outlook }) {
  if (!outlook) return null

  const stanceTheme =
    outlook.stance === 'RISK_ON'
      ? {
          badge: 'bg-emerald-50 text-emerald-700 border-emerald-200',
          label: 'GLOBAL OUTLOOK: RISK ON',
        }
      : outlook.stance === 'RISK_OFF'
        ? {
            badge: 'bg-rose-50 text-rose-700 border-rose-200',
            label: 'GLOBAL OUTLOOK: RISK OFF',
          }
        : {
            badge: 'bg-amber-50 text-amber-700 border-amber-200',
            label: 'GLOBAL OUTLOOK: MIXED',
          }

  return (
    <div className="rounded-2xl border border-slate-200/90 bg-white p-4 sm:p-5 shadow-sm shadow-slate-200/50 space-y-3.5">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-2">
        <div className="flex items-center gap-2.5 flex-wrap">
          <Globe2 className="w-4 h-4 text-sky-600 shrink-0" />
          <h3 className="text-sm font-bold text-slate-900">Global Cues & Macro Backdrop</h3>
          <span className={`rounded-full border px-2.5 py-0.5 text-[10px] font-bold tracking-wide ${stanceTheme.badge}`}>
            {stanceTheme.label}
          </span>
        </div>
        <p className="text-xs text-slate-600">{outlook.summary}</p>
      </div>

      {outlook.cues && outlook.cues.length > 0 && (
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2.5">
          {outlook.cues.map((cue) => {
            const sigCls =
              cue.signal === 'POSITIVE'
                ? 'border-emerald-200/90 bg-emerald-50/50'
                : cue.signal === 'NEGATIVE'
                  ? 'border-rose-200/90 bg-rose-50/50'
                  : 'border-slate-200/80 bg-slate-50'
            const chgCls = cue.change_pct >= 0 ? 'text-emerald-600' : 'text-rose-600'
            const formattedVal =
              cue.unit === '$'
                ? `$${cue.last_price.toFixed(2)}`
                : cue.unit === '₹'
                  ? `₹${cue.last_price.toFixed(2)}`
                  : cue.unit === '%'
                    ? `${cue.last_price.toFixed(2)}%`
                    : cue.last_price.toLocaleString('en-IN', { maximumFractionDigits: 1 })

            return (
              <div key={cue.symbol} className={`rounded-xl border px-3 py-2.5 ${sigCls}`}>
                <div className="flex items-center justify-between text-[10px]">
                  <span className="font-semibold text-slate-600 truncate">{cue.name}</span>
                  <span className="text-slate-400">{cue.region}</span>
                </div>
                <div className="mt-1 flex items-baseline justify-between gap-1">
                  <span className="text-sm font-bold font-mono tabular-nums text-slate-900">
                    {formattedVal}
                  </span>
                  <span className={`text-[11px] font-mono font-semibold tabular-nums ${chgCls}`}>
                    {formatPct(cue.change_pct)}
                  </span>
                </div>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}

export default function ExpertRadar({ data, loading, error, onRefresh, onSelectSymbol }) {
  const [filterMode, setFilterMode] = useState('all')

  const filteredPicks = useMemo(() => {
    const list = data?.picks || []
    if (filterMode === 'strong_fund') {
      return list.filter((p) => p.fundamental_rating === 'STRONG')
    }
    if (filterMode === 'brokerage') {
      return list.filter((p) => (p.broker_mentions && p.broker_mentions.length > 0) || p.discovery_source.toLowerCase().includes('call') || p.discovery_source.toLowerCase().includes('brokerage'))
    }
    return list
  }, [data, filterMode])

  const fundStyles = {
    STRONG: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    MODERATE: 'bg-sky-50 text-sky-700 border-sky-200',
    CAUTIOUS: 'bg-amber-50 text-amber-700 border-amber-200',
  }

  const outlookStyles = {
    BUY: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    HOLD: 'bg-amber-50 text-amber-700 border-amber-200',
    SELL: 'bg-rose-50 text-rose-700 border-rose-200',
  }

  return (
    <div className="space-y-6">
      {/* Global Macro & Market Trends Strip */}
      <GlobalMacroStrip outlook={data?.global_outlook} />

      {/* Discovery KPI Bar */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3.5">
        <div className="rounded-xl border border-slate-200/90 bg-white p-4 shadow-sm shadow-slate-200/50">
          <div className="text-[11px] uppercase tracking-wider text-slate-500">News & Recos Scanned</div>
          <div className="mt-1 flex items-baseline gap-2">
            <span className="text-2xl font-bold font-mono tabular-nums text-slate-900">
              {data?.headlines_scanned ?? '—'}
            </span>
            <span className="text-xs text-slate-500">live feeds</span>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200/90 bg-white p-4 shadow-sm shadow-slate-200/50">
          <div className="text-[11px] uppercase tracking-wider text-slate-500">Beyond Top-35 Found</div>
          <div className="mt-1 flex items-baseline gap-2">
            <span className="text-2xl font-bold font-mono tabular-nums text-sky-600">
              {data?.candidates_discovered ?? '—'}
            </span>
            <span className="text-xs text-slate-500">midcap / buzzing</span>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200/90 bg-white p-4 shadow-sm shadow-slate-200/50">
          <div className="text-[11px] uppercase tracking-wider text-slate-500">Validated Ideas</div>
          <div className="mt-1 flex items-baseline gap-2">
            <span className="text-2xl font-bold font-mono tabular-nums text-emerald-600">
              {data?.picks?.length ?? '—'}
            </span>
            <span className="text-xs text-slate-500">fund. + tech mapped</span>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200/90 bg-white p-4 shadow-sm shadow-slate-200/50">
          <div className="text-[11px] uppercase tracking-wider text-slate-500">Strong Fundamentals</div>
          <div className="mt-1 flex items-baseline gap-2">
            <span className="text-2xl font-bold font-mono tabular-nums text-slate-900">
              {data ? data.picks.filter((p) => p.fundamental_rating === 'STRONG').length : '—'}
            </span>
            <span className="text-xs text-slate-500">high ROE / growth</span>
          </div>
        </div>
      </div>

      {/* Controls Bar */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 rounded-xl border border-slate-200/90 bg-white px-4 py-3 shadow-sm shadow-slate-200/40">
        <div className="flex items-center gap-2 flex-wrap">
          <Radar className="w-4 h-4 text-sky-600" />
          <h2 className="text-sm font-bold text-slate-900">
            Expert & News Radar (Beyond Top 35 Leaders)
          </h2>
          <span className="hidden md:inline-flex items-center gap-1 rounded-full bg-sky-50 border border-sky-200 px-2.5 py-0.5 text-[10px] font-semibold text-sky-700">
            News × Fundamentals × Global Macro × Technicals
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {[
            { id: 'all', label: 'All Ideas' },
            { id: 'strong_fund', label: 'Strong Fundamentals' },
            { id: 'brokerage', label: 'Brokerage Calls' },
          ].map((btn) => (
            <button
              key={btn.id}
              type="button"
              onClick={() => setFilterMode(btn.id)}
              className={`inline-flex items-center gap-1 rounded-lg border px-2.5 py-1.5 text-xs font-medium transition-colors ${
                filterMode === btn.id
                  ? 'border-emerald-300 bg-emerald-50 text-emerald-700'
                  : 'border-slate-200 bg-slate-50 text-slate-600 hover:bg-slate-100 hover:text-slate-900'
              }`}
            >
              <Filter className="w-3 h-3" />
              {btn.label}
            </button>
          ))}

          <button
            type="button"
            onClick={() => onRefresh(true)}
            disabled={loading}
            className="inline-flex items-center gap-1.5 rounded-lg border border-sky-200 bg-sky-50 hover:bg-sky-100 disabled:opacity-50 px-3 py-1.5 text-xs font-semibold text-sky-700 transition-colors"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
            {loading ? 'Discovering...' : 'Rescan Radar'}
          </button>
        </div>
      </div>

      {/* Error State */}
      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 flex items-start gap-3 text-sm text-rose-800">
          <AlertCircle className="w-5 h-5 text-rose-600 shrink-0 mt-0.5" />
          <div>
            <div className="font-semibold text-rose-900">Unable to load Expert & News Radar</div>
            <p className="mt-0.5 text-xs text-rose-700">{error}</p>
          </div>
        </div>
      )}

      {/* Loading Skeletons */}
      {loading && !data && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          {[1, 2, 3, 4].map((n) => (
            <div
              key={n}
              className="rounded-2xl border border-slate-200 bg-white p-5 space-y-4 animate-pulse shadow-sm"
            >
              <div className="h-5 w-44 rounded bg-slate-200" />
              <div className="h-24 rounded-xl bg-slate-100" />
              <div className="h-20 rounded-xl bg-slate-100" />
              <div className="h-16 rounded-xl bg-slate-100" />
            </div>
          ))}
        </div>
      )}

      {/* Empty Filter State */}
      {!loading && data && filteredPicks.length === 0 && (
        <div className="rounded-2xl border border-slate-200 bg-white p-10 text-center shadow-sm">
          <Sparkles className="w-8 h-8 text-slate-400 mx-auto" />
          <p className="mt-3 text-sm font-medium text-slate-700">
            No discovered ideas match this filter right now.
          </p>
          <button
            type="button"
            onClick={() => setFilterMode('all')}
            className="mt-3 text-xs font-semibold text-emerald-600 hover:underline"
          >
            Show all Expert & News Radar picks
          </button>
        </div>
      )}

      {/* Discovered Pick Cards */}
      {filteredPicks.length > 0 && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          {filteredPicks.map((pick) => {
            const { technicals, verification, financials, news, sparkline } = pick
            const { trade_plan } = verification
            const isUp = technicals.change_pct >= 0

            return (
              <article
                key={pick.symbol}
                className={`flex flex-col rounded-2xl border bg-white shadow-sm shadow-slate-200/60 hover:border-slate-300 hover:shadow-md transition-all overflow-hidden ${
                  verification.flagged_weak_market ? 'border-amber-300' : 'border-slate-200/90'
                }`}
              >
                {/* Weak Nifty Guardrail */}
                {verification.flagged_weak_market && (
                  <div className="flex items-center gap-2 bg-rose-50 border-b border-rose-200 px-4 py-2 text-[11px] font-semibold text-rose-700">
                    <AlertTriangle className="w-3.5 h-3.5 text-rose-600 shrink-0" />
                    <span>WEAK NIFTY 50 FLAG: Size down midcap/news trades & honor stop-loss strictly</span>
                  </div>
                )}

                {/* Discovery Source Banner */}
                <div className="flex items-center justify-between gap-2 bg-sky-50/80 border-b border-sky-100 px-5 py-2">
                  <div className="flex items-center gap-1.5 min-w-0">
                    <Sparkles className="w-3.5 h-3.5 text-sky-600 shrink-0" />
                    <span className="text-[11px] font-bold text-sky-800 shrink-0">
                      {pick.discovery_source}
                    </span>
                    {pick.broker_mentions.length > 0 && (
                      <span className="hidden sm:inline text-[10px] font-medium text-sky-700 truncate">
                        · {pick.broker_mentions.join(', ')}
                      </span>
                    )}
                  </div>
                  <span className="text-[10px] font-mono text-slate-500 shrink-0">Non-Top-35</span>
                </div>

                <div className="p-5 flex-1 flex flex-col gap-4">
                  {/* Top Row: Identity, Price, Sparkline, Confidence */}
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <h3 className="text-lg font-extrabold tracking-tight text-slate-900">
                          {pick.symbol}
                        </h3>
                        <span
                          className={`rounded-md border px-2 py-0.5 text-[11px] font-bold ${
                            outlookStyles[verification.outlook] || outlookStyles.HOLD
                          }`}
                        >
                          {verification.outlook}
                        </span>
                        <span
                          className={`rounded-md border px-2 py-0.5 text-[10px] font-semibold ${
                            fundStyles[pick.fundamental_rating] || fundStyles.MODERATE
                          }`}
                        >
                          Fundamentals: {pick.fundamental_rating}
                        </span>
                      </div>
                      <p className="mt-0.5 text-xs text-slate-600 truncate">
                        {pick.company_name} · <span className="text-slate-400">{pick.sector}</span>
                      </p>
                      <div className="mt-2 flex items-baseline gap-2.5">
                        <span className="text-2xl font-bold font-mono tabular-nums text-slate-900">
                          {formatINR(technicals.last_price)}
                        </span>
                        <span
                          className={`inline-flex items-center gap-0.5 text-xs font-semibold font-mono tabular-nums ${
                            isUp ? 'text-emerald-600' : 'text-rose-600'
                          }`}
                        >
                          {isUp ? <TrendingUp className="w-3.5 h-3.5" /> : <TrendingDown className="w-3.5 h-3.5" />}
                          {formatPct(technicals.change_pct)}
                        </span>
                        <span className="text-[11px] font-mono text-slate-500">
                          5D: {formatPct(technicals.five_day_return_pct)}
                        </span>
                      </div>
                    </div>

                    <div className="flex items-center gap-3 shrink-0">
                      {sparkline && sparkline.length > 2 && (
                        <div className="hidden sm:block w-24 h-10">
                          <ResponsiveContainer width="100%" height="100%">
                            <LineChart data={sparkline}>
                              <YAxis domain={['dataMin', 'dataMax']} hide />
                              <Line
                                type="monotone"
                                dataKey="close"
                                stroke={technicals.five_day_return_pct >= 0 ? '#059669' : '#e11d48'}
                                strokeWidth={1.8}
                                dot={false}
                                isAnimationActive={false}
                              />
                            </LineChart>
                          </ResponsiveContainer>
                        </div>
                      )}
                      <ConfidenceRing score={verification.confidence_score} />
                    </div>
                  </div>

                  {/* Discovery Reason Quote */}
                  <div className="rounded-xl bg-slate-50 border border-slate-200/80 px-3.5 py-2.5 text-xs text-slate-700 leading-snug">
                    <span className="font-semibold text-slate-900">Why Discovered: </span>
                    {pick.discovery_reason}
                  </div>

                  {/* Fundamentals & Global Macro Mapping Grid */}
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                    <div className="rounded-xl border border-slate-200/80 bg-slate-50/80 p-3 space-y-1">
                      <div className="flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-wider text-slate-600">
                        <Building2 className="w-3.5 h-3.5 text-sky-600" />
                        Fundamental Mapping
                      </div>
                      <p className="text-[11px] text-slate-700 leading-snug">{pick.fundamental_summary}</p>
                      <div className="flex flex-wrap gap-2 pt-1 text-[10px] font-mono text-slate-500">
                        {financials.trailing_pe && <span>P/E {financials.trailing_pe}×</span>}
                        {financials.roe_pct !== null && <span>ROE {financials.roe_pct.toFixed(1)}%</span>}
                        {financials.revenue_growth_pct !== null && (
                          <span>Rev {formatPct(financials.revenue_growth_pct)}</span>
                        )}
                      </div>
                    </div>

                    <div className="rounded-xl border border-slate-200/80 bg-slate-50/80 p-3 space-y-1">
                      <div className="flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-wider text-slate-600">
                        <Globe2 className="w-3.5 h-3.5 text-emerald-600" />
                        Market & Global Outlook Fit
                      </div>
                      <p className="text-[11px] text-slate-700 leading-snug">{pick.global_macro_fit}</p>
                    </div>
                  </div>

                  {/* Swing Trade Plan & Stop-Loss Invalidation */}
                  <div className="rounded-xl bg-slate-50/80 border border-slate-200/80 p-3.5 space-y-2.5">
                    <div className="grid grid-cols-3 gap-2 text-center">
                      <div className="rounded-lg bg-white border border-slate-200 py-2 px-2">
                        <div className="text-[10px] uppercase text-slate-500">Entry</div>
                        <div className="mt-0.5 text-sm font-bold font-mono text-sky-700">
                          {formatINR(trade_plan.entry_price)}
                        </div>
                      </div>
                      <div className="rounded-lg bg-emerald-50/80 border border-emerald-200 py-2 px-2">
                        <div className="text-[10px] uppercase text-emerald-700 flex items-center justify-center gap-1">
                          <Target className="w-3 h-3" /> Target
                        </div>
                        <div className="mt-0.5 text-sm font-bold font-mono text-emerald-700">
                          {formatINR(trade_plan.target_price)}
                        </div>
                        <div className="text-[10px] font-mono font-semibold text-emerald-600">
                          +{trade_plan.expected_upside_pct.toFixed(2)}%
                        </div>
                      </div>
                      <div className="rounded-lg bg-white border border-slate-200 py-2 px-2">
                        <div className="text-[10px] uppercase text-slate-500">Risk : Reward</div>
                        <div className="mt-0.5 text-sm font-bold font-mono text-slate-900">
                          1 : {trade_plan.risk_reward_ratio.toFixed(2)}
                        </div>
                        <div className="text-[10px] text-slate-400">RSI {technicals.rsi14.toFixed(0)} · {technicals.relative_volume.toFixed(1)}×</div>
                      </div>
                    </div>

                    <div className="rounded-lg border border-rose-200 bg-rose-50/85 px-3 py-2">
                      <div className="flex items-center justify-between gap-2">
                        <span className="inline-flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-rose-700">
                          <ShieldAlert className="w-3.5 h-3.5 text-rose-600" />
                          Stop-Loss Invalidation
                        </span>
                        <span className="text-xs font-bold font-mono text-rose-700">
                          {formatINR(trade_plan.stop_loss)} (-{trade_plan.stop_loss_risk_pct.toFixed(2)}%)
                        </span>
                      </div>
                      <p className="mt-1 text-[11px] text-rose-800/90 leading-snug">
                        {trade_plan.stop_loss_invalidation}
                      </p>
                    </div>
                  </div>

                  {/* Verification Summary & Latest Headline */}
                  <p className="text-xs leading-relaxed text-slate-600">
                    {verification.verification_summary}
                  </p>

                  {news && news.length > 0 && (
                    <div className="pt-2 border-t border-slate-200/80">
                      <a
                        href={news[0].url || '#'}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="flex items-center justify-between gap-2 text-[11px] text-slate-600 hover:text-sky-700 transition-colors"
                      >
                        <span className="inline-flex items-center gap-1.5 truncate">
                          <Newspaper className="w-3.5 h-3.5 shrink-0 text-slate-400" />
                          <span className="truncate">{news[0].title}</span>
                        </span>
                        <ExternalLink className="w-3 h-3 shrink-0 text-slate-400" />
                      </a>
                    </div>
                  )}
                </div>

                {/* Footer CTA */}
                <div className="border-t border-slate-200/80 bg-slate-50/70 px-5 py-3 flex items-center justify-between">
                  <span className="text-[11px] text-slate-500">
                    {verification.verification_engine.startsWith('Gemini') ? 'Gemini Verified' : 'Quant Verified'} · Setup{' '}
                    <span className="font-mono font-semibold text-slate-800">{technicals.setup_score}/100</span>
                  </span>
                  <button
                    type="button"
                    onClick={() => onSelectSymbol(pick.symbol)}
                    className="inline-flex items-center gap-1 text-xs font-semibold text-emerald-700 hover:text-emerald-800 transition-colors"
                  >
                    Deep Stock Analysis
                    <ArrowUpRight className="w-3.5 h-3.5" />
                  </button>
                </div>
              </article>
            )
          })}
        </div>
      )}
    </div>
  )
}

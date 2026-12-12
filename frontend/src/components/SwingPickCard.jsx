import React from 'react'
import {
  AlertTriangle,
  ArrowUpRight,
  BrainCircuit,
  ExternalLink,
  Newspaper,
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
        <circle
          cx="24"
          cy="24"
          r={radius}
          fill="none"
          stroke="#e2e8f0"
          strokeWidth="4"
        />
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

export default function SwingPickCard({ pick, onSelectSymbol }) {
  const { technicals, verification, news, sparkline } = pick
  const { trade_plan } = verification
  const isUp = technicals.change_pct >= 0

  const alignmentStyles = {
    ALIGNED: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    MIXED: 'bg-amber-50 text-amber-700 border-amber-200',
    DIVERGENT: 'bg-rose-50 text-rose-700 border-rose-200',
  }

  const outlookStyles = {
    BUY: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    HOLD: 'bg-amber-50 text-amber-700 border-amber-200',
    SELL: 'bg-rose-50 text-rose-700 border-rose-200',
  }

  // Visual progress bar ratios for Stop-Loss -> Entry -> Target
  const totalSpan = Math.max(trade_plan.target_price - trade_plan.stop_loss, 0.01)
  const entryPct = Math.min(
    80,
    Math.max(20, ((trade_plan.entry_price - trade_plan.stop_loss) / totalSpan) * 100)
  )

  return (
    <article
      className={`group relative flex flex-col rounded-2xl border bg-white transition-all duration-200 hover:border-slate-300 hover:shadow-md shadow-sm shadow-slate-200/60 overflow-hidden ${
        verification.flagged_weak_market ? 'border-amber-300' : 'border-slate-200/90'
      }`}
    >
      {/* Weak Market Guardrail Flag Banner on Card */}
      {verification.flagged_weak_market && (
        <div className="flex items-center gap-2 bg-rose-50 border-b border-rose-200 px-4 py-2 text-[11px] font-semibold text-rose-700">
          <AlertTriangle className="w-3.5 h-3.5 text-rose-600 shrink-0" />
          <span>WEAK NIFTY 50 FLAG: Broader market weak — size down & respect stop-loss strictly</span>
        </div>
      )}

      <div className="p-5 flex-1 flex flex-col gap-4">
        {/* Header: Ticker, LTP, Confidence Gauge */}
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <h3 className="text-lg font-extrabold tracking-tight text-slate-900">
                {pick.symbol}
              </h3>
              <span className="rounded bg-slate-100 border border-slate-200/80 px-1.5 py-0.5 text-[10px] font-mono text-slate-500">
                NSE
              </span>
              <span
                className={`rounded-md border px-2 py-0.5 text-[11px] font-bold tracking-wide ${
                  outlookStyles[verification.outlook] || outlookStyles.HOLD
                }`}
              >
                {verification.outlook}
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
            </div>
          </div>

          <div className="flex flex-col items-end gap-1">
            <div className="flex items-center gap-2">
              <div className="text-right">
                <div className="text-[10px] uppercase tracking-wider text-slate-500">Confidence</div>
                <div className="text-[11px] font-semibold text-slate-700">
                  {verification.confidence_score >= 75
                    ? 'High'
                    : verification.confidence_score >= 58
                      ? 'Moderate'
                      : 'Cautious'}
                </div>
              </div>
              <ConfidenceRing score={verification.confidence_score} />
            </div>
          </div>
        </div>

        {/* Mini Sparkline + Alignment Chips */}
        <div className="flex items-center justify-between gap-3 rounded-xl bg-slate-50 border border-slate-200/80 px-3 py-2">
          <div className="flex flex-wrap items-center gap-1.5">
            <span
              className={`inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-[10px] font-semibold ${
                alignmentStyles[verification.technical_alignment] || alignmentStyles.MIXED
              }`}
            >
              <BrainCircuit className="w-3 h-3" />
              News×Tech: {verification.technical_alignment}
            </span>
            <span className="rounded-md bg-white border border-slate-200 px-2 py-0.5 text-[10px] font-medium text-slate-600">
              {trade_plan.holding_horizon}
            </span>
          </div>

          {sparkline && sparkline.length > 2 && (
            <div className="w-24 h-8 shrink-0">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={sparkline}>
                  <YAxis domain={['dataMin', 'dataMax']} hide />
                  <Line
                    type="monotone"
                    dataKey="ema20"
                    stroke="#0284c7"
                    strokeWidth={1.1}
                    strokeDasharray="2 2"
                    dot={false}
                    isAnimationActive={false}
                  />
                  <Line
                    type="monotone"
                    dataKey="close"
                    stroke={technicals.five_day_return_pct >= 0 ? '#059669' : '#e11d48'}
                    strokeWidth={1.75}
                    dot={false}
                    isAnimationActive={false}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        {/* Risk-Reward Levels: Entry, Target (3-6%), Risk:Reward */}
        <div className="rounded-xl bg-slate-50/80 border border-slate-200/80 p-3.5 space-y-3">
          <div className="grid grid-cols-3 gap-2 text-center">
            <div className="rounded-lg bg-white border border-slate-200/90 py-2 px-2">
              <div className="text-[10px] uppercase tracking-wider text-slate-500">Entry</div>
              <div className="mt-0.5 text-sm font-bold font-mono tabular-nums text-sky-700">
                {formatINR(trade_plan.entry_price)}
              </div>
              <div className="text-[10px] text-slate-400">Zone</div>
            </div>

            <div className="rounded-lg bg-emerald-50/80 border border-emerald-200 py-2 px-2">
              <div className="text-[10px] uppercase tracking-wider text-emerald-700 flex items-center justify-center gap-1">
                <Target className="w-3 h-3" /> Target
              </div>
              <div className="mt-0.5 text-sm font-bold font-mono tabular-nums text-emerald-700">
                {formatINR(trade_plan.target_price)}
              </div>
              <div className="text-[10px] font-mono font-semibold text-emerald-600">
                +{trade_plan.expected_upside_pct.toFixed(2)}%
              </div>
            </div>

            <div className="rounded-lg bg-white border border-slate-200/90 py-2 px-2">
              <div className="text-[10px] uppercase tracking-wider text-slate-500">Risk : Reward</div>
              <div className="mt-0.5 text-sm font-bold font-mono tabular-nums text-slate-900">
                1 : {trade_plan.risk_reward_ratio.toFixed(2)}
              </div>
              <div className="text-[10px] text-slate-400">ATR {technicals.atr_pct.toFixed(1)}%</div>
            </div>
          </div>

          {/* Visual R:R Ladder Bar */}
          <div>
            <div className="h-2 w-full rounded-full overflow-hidden flex bg-slate-200">
              <div
                style={{ width: `${entryPct}%` }}
                className="bg-gradient-to-r from-rose-400 to-rose-300"
                title={`Stop-Loss Risk: -${trade_plan.stop_loss_risk_pct}%`}
              />
              <div
                style={{ width: `${100 - entryPct}%` }}
                className="bg-gradient-to-r from-emerald-400 to-emerald-500"
                title={`Target Upside: +${trade_plan.expected_upside_pct}%`}
              />
            </div>
            <div className="mt-1 flex justify-between text-[10px] font-mono text-slate-500">
              <span className="text-rose-600 font-medium">SL {formatINR(trade_plan.stop_loss)}</span>
              <span className="text-sky-600 font-medium">Entry</span>
              <span className="text-emerald-600 font-medium">Tgt {formatINR(trade_plan.target_price)}</span>
            </div>
          </div>

          {/* Dedicated High-Visibility Stop-Loss Invalidation Box */}
          <div className="rounded-lg border border-rose-200 bg-rose-50/80 p-2.5">
            <div className="flex items-center justify-between gap-2">
              <span className="inline-flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-rose-700">
                <ShieldAlert className="w-3.5 h-3.5 text-rose-600" />
                Stop-Loss Invalidation
              </span>
              <span className="text-xs font-bold font-mono tabular-nums text-rose-700">
                {formatINR(trade_plan.stop_loss)} (-{trade_plan.stop_loss_risk_pct.toFixed(2)}%)
              </span>
            </div>
            <p className="mt-1 text-[11px] leading-snug text-rose-800/90">
              {trade_plan.stop_loss_invalidation}
            </p>
          </div>
        </div>

        {/* Key Technical Indicators Strip */}
        <div className="grid grid-cols-5 gap-1.5 text-center">
          {[
            { label: '20 EMA', val: formatINR(technicals.ema20, 0), cls: 'text-sky-700' },
            { label: '50 EMA', val: formatINR(technicals.ema50, 0), cls: 'text-amber-700' },
            {
              label: 'RSI(14)',
              val: technicals.rsi14.toFixed(1),
              cls:
                technicals.rsi14 > 70
                  ? 'text-rose-600'
                  : technicals.rsi14 >= 50
                    ? 'text-emerald-600'
                    : 'text-slate-700',
            },
            { label: 'ATR(14)', val: `₹${technicals.atr14.toFixed(1)}`, cls: 'text-slate-800' },
            {
              label: 'RVOL',
              val: `${technicals.relative_volume.toFixed(2)}×`,
              cls: technicals.relative_volume >= 1.2 ? 'text-emerald-600' : 'text-slate-700',
            },
          ].map((m) => (
            <div
              key={m.label}
              className="rounded-lg bg-slate-50 border border-slate-200/80 py-1.5 px-1"
            >
              <div className="text-[9px] uppercase tracking-wider text-slate-500">{m.label}</div>
              <div className={`mt-0.5 text-[11px] font-mono font-semibold tabular-nums ${m.cls}`}>
                {m.val}
              </div>
            </div>
          ))}
        </div>

        {/* Catalysts & Verification Summary */}
        <div className="space-y-2">
          <div className="flex items-center justify-between text-[11px]">
            <span className="inline-flex items-center gap-1.5 font-semibold text-slate-800">
              <Sparkles className="w-3.5 h-3.5 text-sky-600" />
              Key Catalysts & Verification
            </span>
            <span className="text-[10px] font-medium text-slate-500 truncate max-w-[180px]" title={verification.verification_engine}>
              {verification.verification_engine.startsWith('Gemini') ? 'Gemini Verified' : 'Quant Verified'}
            </span>
          </div>
          <p className="text-xs leading-relaxed text-slate-600">
            {verification.verification_summary}
          </p>
          {verification.catalysts && verification.catalysts.length > 0 && (
            <ul className="space-y-1 pt-0.5">
              {verification.catalysts.slice(0, 3).map((cat, idx) => (
                <li key={idx} className="flex items-start gap-2 text-[11px] text-slate-600 leading-snug">
                  <span className="mt-1.5 h-1.5 w-1.5 rounded-full bg-emerald-500 shrink-0" />
                  <span>{cat}</span>
                </li>
              ))}
            </ul>
          )}
        </div>

        {/* Latest Headline Link */}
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
                {news[0].category === 'brokerage_call' && (
                  <span className="rounded bg-sky-50 border border-sky-200 px-1.5 py-0.2 text-[9px] font-bold text-sky-700 uppercase shrink-0">
                    {news[0].broker_name || 'Brokerage'}
                  </span>
                )}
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
          Setup Score:{' '}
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
}

import React from 'react'
import {
  Activity,
  AlertTriangle,
  ShieldAlert,
  ShieldCheck,
  TrendingDown,
  TrendingUp,
} from 'lucide-react'
import { ResponsiveContainer, AreaChart, Area } from 'recharts'
import { formatPct } from '../api/client'

export default function NiftyBanner({ regime, loading }) {
  if (loading && !regime) {
    return (
      <div className="rounded-2xl border border-slate-200 bg-white p-4 animate-pulse shadow-sm">
        <div className="h-5 w-64 rounded bg-slate-200" />
      </div>
    )
  }

  if (!regime) return null

  const isWeak = regime.is_weak
  const isBullish = regime.regime === 'BULLISH'

  const theme = isWeak
    ? {
        border: 'border-rose-200',
        bg: 'bg-gradient-to-r from-rose-50/70 via-white to-white',
        badge: 'bg-rose-50 text-rose-700 border-rose-200',
        stroke: '#e11d48',
        fill: '#f43f5e',
        Icon: ShieldAlert,
        label: 'WEAK MARKET FILTER ACTIVE',
      }
    : isBullish
      ? {
          border: 'border-emerald-200',
          bg: 'bg-gradient-to-r from-emerald-50/70 via-white to-white',
          badge: 'bg-emerald-50 text-emerald-700 border-emerald-200',
          stroke: '#059669',
          fill: '#10b981',
          Icon: ShieldCheck,
          label: 'BULLISH NIFTY TAPE',
        }
      : {
          border: 'border-amber-200',
          bg: 'bg-gradient-to-r from-amber-50/70 via-white to-white',
          badge: 'bg-amber-50 text-amber-700 border-amber-200',
          stroke: '#d97706',
          fill: '#f59e0b',
          Icon: Activity,
          label: 'NEUTRAL / SELECTIVE TAPE',
        }

  const RegimeIcon = theme.Icon
  const changePositive = regime.change_pct >= 0

  return (
    <section className={`rounded-2xl border ${theme.border} ${theme.bg} p-4 sm:p-5 shadow-sm shadow-slate-200/60`}>
      <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
        {/* Left: Index level & regime pill */}
        <div className="flex flex-wrap items-center gap-4">
          <div className="flex items-center gap-3">
            <div
              className={`h-11 w-11 rounded-xl border flex items-center justify-center ${theme.badge}`}
            >
              <RegimeIcon className="w-5 h-5" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                  Nifty 50 Trend Filter
                </span>
                <span
                  className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[11px] font-bold tracking-wide ${theme.badge}`}
                >
                  {theme.label}
                </span>
              </div>
              <div className="mt-0.5 flex items-baseline gap-2.5">
                <span className="text-2xl font-bold font-mono tabular-nums text-slate-900">
                  {Number(regime.last_price).toLocaleString('en-IN', {
                    minimumFractionDigits: 2,
                    maximumFractionDigits: 2,
                  })}
                </span>
                <span
                  className={`inline-flex items-center gap-1 text-sm font-semibold font-mono tabular-nums ${
                    changePositive ? 'text-emerald-600' : 'text-rose-600'
                  }`}
                >
                  {changePositive ? <TrendingUp className="w-4 h-4" /> : <TrendingDown className="w-4 h-4" />}
                  {formatPct(regime.change_pct)}
                </span>
                <span className="text-xs text-slate-500 font-mono tabular-nums">
                  5D: <span className={regime.five_day_change_pct >= 0 ? 'text-emerald-600 font-medium' : 'text-rose-600 font-medium'}>{formatPct(regime.five_day_change_pct)}</span>
                </span>
              </div>
            </div>
          </div>
        </div>

        {/* Middle: Technical telemetry */}
        <div className="grid grid-cols-3 gap-3 sm:gap-5 border-t lg:border-t-0 lg:border-l border-slate-200/90 pt-3 lg:pt-0 lg:pl-5">
          <div>
            <div className="text-[11px] uppercase tracking-wider text-slate-500">20 EMA</div>
            <div className="mt-0.5 text-sm font-mono font-semibold tabular-nums text-sky-700">
              {Number(regime.ema20).toLocaleString('en-IN', { maximumFractionDigits: 1 })}
            </div>
            <div className="text-[11px] text-slate-500">
              {regime.last_price >= regime.ema20 ? 'Above 20E' : 'Below 20E'}
            </div>
          </div>
          <div>
            <div className="text-[11px] uppercase tracking-wider text-slate-500">50 EMA</div>
            <div className="mt-0.5 text-sm font-mono font-semibold tabular-nums text-amber-700">
              {Number(regime.ema50).toLocaleString('en-IN', { maximumFractionDigits: 1 })}
            </div>
            <div className="text-[11px] text-slate-500">
              {regime.ema20 >= regime.ema50 ? '20E > 50E' : '20E < 50E'}
            </div>
          </div>
          <div>
            <div className="text-[11px] uppercase tracking-wider text-slate-500">RSI (14)</div>
            <div
              className={`mt-0.5 text-sm font-mono font-semibold tabular-nums ${
                regime.rsi14 >= 55
                  ? 'text-emerald-600'
                  : regime.rsi14 < 45
                    ? 'text-rose-600'
                    : 'text-amber-600'
              }`}
            >
              {regime.rsi14.toFixed(1)}
            </div>
            <div className="text-[11px] text-slate-500">Momentum</div>
          </div>
        </div>

        {/* Right: Mini sparkline */}
        {regime.history && regime.history.length > 2 && (
          <div className="hidden xl:block w-40 h-12 shrink-0">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={regime.history}>
                <defs>
                  <linearGradient id="niftyGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor={theme.fill} stopOpacity={0.22} />
                    <stop offset="100%" stopColor={theme.fill} stopOpacity={0.0} />
                  </linearGradient>
                </defs>
                <Area
                  type="monotone"
                  dataKey="close"
                  stroke={theme.stroke}
                  strokeWidth={2}
                  fill="url(#niftyGrad)"
                  isAnimationActive={false}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        )}
      </div>

      {/* Guardrail advisory strip */}
      <div
        className={`mt-3.5 flex items-start gap-2.5 rounded-xl px-3.5 py-2.5 text-xs leading-relaxed border ${
          isWeak
            ? 'bg-rose-50/80 border-rose-200 text-rose-800'
            : isBullish
              ? 'bg-emerald-50/70 border-emerald-200/80 text-slate-700'
              : 'bg-amber-50/80 border-amber-200 text-amber-900'
        }`}
      >
        <AlertTriangle
          className={`w-4 h-4 shrink-0 mt-0.5 ${
            isWeak ? 'text-rose-600' : isBullish ? 'text-emerald-600' : 'text-amber-600'
          }`}
        />
        <div>
          <span className="font-semibold text-slate-900">Guardrail Status: </span>
          {regime.guardrail_message}
        </div>
      </div>
    </section>
  )
}

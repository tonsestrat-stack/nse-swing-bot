import React, { useMemo, useState } from 'react'
import {
  AlertCircle,
  Filter,
  Flame,
  RefreshCw,
  SlidersHorizontal,
  Sparkles,
  Target,
} from 'lucide-react'
import SwingPickCard from './SwingPickCard'

export default function TopSwingPicks({
  data,
  loading,
  error,
  onRefresh,
  onSelectSymbol,
}) {
  const [sortBy, setSortBy] = useState('confidence')
  const [onlyAligned, setOnlyAligned] = useState(false)

  const filteredPicks = useMemo(() => {
    if (!data?.picks) return []
    let list = [...data.picks]
    if (onlyAligned) {
      list = list.filter((p) => p.verification.technical_alignment === 'ALIGNED')
    }
    list.sort((a, b) => {
      if (sortBy === 'upside') {
        return b.verification.trade_plan.expected_upside_pct - a.verification.trade_plan.expected_upside_pct
      }
      if (sortBy === 'rvol') {
        return b.technicals.relative_volume - a.technicals.relative_volume
      }
      if (sortBy === 'rr') {
        return b.verification.trade_plan.risk_reward_ratio - a.verification.trade_plan.risk_reward_ratio
      }
      return b.verification.confidence_score - a.verification.confidence_score
    })
    return list
  }, [data, sortBy, onlyAligned])

  const stats = useMemo(() => {
    const picks = data?.picks || []
    if (!picks.length) return { avgConf: 0, avgUpside: 0, avgRR: 0, buyCount: 0 }
    const avgConf = Math.round(
      picks.reduce((acc, p) => acc + p.verification.confidence_score, 0) / picks.length
    )
    const avgUpside = (
      picks.reduce((acc, p) => acc + p.verification.trade_plan.expected_upside_pct, 0) /
      picks.length
    ).toFixed(2)
    const avgRR = (
      picks.reduce((acc, p) => acc + p.verification.trade_plan.risk_reward_ratio, 0) / picks.length
    ).toFixed(2)
    const buyCount = picks.filter((p) => p.verification.outlook === 'BUY').length
    return { avgConf, avgUpside, avgRR, buyCount }
  }, [data])

  return (
    <div className="space-y-6">
      {/* Top KPI Summary Strip */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3.5">
        <div className="rounded-xl border border-slate-200/90 bg-white p-4 shadow-sm shadow-slate-200/50">
          <div className="text-[11px] uppercase tracking-wider text-slate-500">Validated Picks</div>
          <div className="mt-1 flex items-baseline gap-2">
            <span className="text-2xl font-bold font-mono tabular-nums text-slate-900">
              {data?.picks?.length ?? '—'}
            </span>
            <span className="text-xs text-slate-500">
              from {data?.scanned_count ?? '—'} NSE leaders
            </span>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200/90 bg-white p-4 shadow-sm shadow-slate-200/50">
          <div className="text-[11px] uppercase tracking-wider text-slate-500">Avg Confidence</div>
          <div className="mt-1 flex items-baseline gap-2">
            <span className="text-2xl font-bold font-mono tabular-nums text-emerald-600">
              {data ? `${stats.avgConf}%` : '—'}
            </span>
            <span className="text-xs text-slate-500">{stats.buyCount} BUY signals</span>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200/90 bg-white p-4 shadow-sm shadow-slate-200/50">
          <div className="text-[11px] uppercase tracking-wider text-slate-500">Target Swing Band</div>
          <div className="mt-1 flex items-baseline gap-2">
            <span className="text-2xl font-bold font-mono tabular-nums text-sky-600">
              {data ? `+${stats.avgUpside}%` : '3–6%'}
            </span>
            <span className="text-xs text-slate-500">1–7 trading days</span>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200/90 bg-white p-4 shadow-sm shadow-slate-200/50">
          <div className="text-[11px] uppercase tracking-wider text-slate-500">Avg Risk : Reward</div>
          <div className="mt-1 flex items-baseline gap-2">
            <span className="text-2xl font-bold font-mono tabular-nums text-slate-900">
              {data ? `1 : ${stats.avgRR}` : '—'}
            </span>
            <span className="text-xs text-slate-500">ATR-anchored SL</span>
          </div>
        </div>
      </div>

      {/* Controls Bar */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 rounded-xl border border-slate-200/90 bg-white px-4 py-3 shadow-sm shadow-slate-200/40">
        <div className="flex items-center gap-2">
          <Flame className="w-4 h-4 text-emerald-600" />
          <h2 className="text-sm font-bold text-slate-900">
            Validated 1–7 Day NSE Swing Candidates
          </h2>
          <span className="hidden md:inline-flex items-center gap-1 rounded-full bg-emerald-50 border border-emerald-200 px-2.5 py-0.5 text-[10px] font-semibold text-emerald-700">
            <Target className="w-3 h-3" /> 3%–6% Upside Target
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <div className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs text-slate-700">
            <SlidersHorizontal className="w-3.5 h-3.5 text-slate-400" />
            <span className="text-slate-500">Sort:</span>
            <select
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value)}
              className="bg-transparent text-slate-800 font-medium focus:outline-none cursor-pointer"
            >
              <option value="confidence" className="bg-white">Confidence Score</option>
              <option value="upside" className="bg-white">Target Upside %</option>
              <option value="rr" className="bg-white">Risk : Reward</option>
              <option value="rvol" className="bg-white">Relative Volume</option>
            </select>
          </div>

          <button
            type="button"
            onClick={() => setOnlyAligned((v) => !v)}
            className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors ${
              onlyAligned
                ? 'border-emerald-300 bg-emerald-50 text-emerald-700'
                : 'border-slate-200 bg-slate-50 text-slate-600 hover:bg-slate-100 hover:text-slate-900'
            }`}
          >
            <Filter className="w-3.5 h-3.5" />
            Aligned Only
          </button>

          <button
            type="button"
            onClick={() => onRefresh(true)}
            disabled={loading}
            className="inline-flex items-center gap-1.5 rounded-lg border border-sky-200 bg-sky-50 hover:bg-sky-100 disabled:opacity-50 px-3 py-1.5 text-xs font-semibold text-sky-700 transition-colors"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
            {loading ? 'Scanning NSE...' : 'Rescan Market'}
          </button>
        </div>
      </div>

      {/* Error State */}
      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 flex items-start gap-3 text-sm text-rose-800">
          <AlertCircle className="w-5 h-5 text-rose-600 shrink-0 mt-0.5" />
          <div>
            <div className="font-semibold text-rose-900">Unable to load swing picks</div>
            <p className="mt-0.5 text-xs text-rose-700">{error}</p>
          </div>
        </div>
      )}

      {/* Loading Skeletons */}
      {loading && !data && (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-5">
          {[1, 2, 3, 4, 5, 6].map((n) => (
            <div
              key={n}
              className="rounded-2xl border border-slate-200 bg-white p-5 space-y-4 animate-pulse shadow-sm"
            >
              <div className="flex justify-between">
                <div className="space-y-2">
                  <div className="h-5 w-28 rounded bg-slate-200" />
                  <div className="h-3 w-40 rounded bg-slate-100" />
                  <div className="h-7 w-32 rounded bg-slate-200" />
                </div>
                <div className="h-12 w-12 rounded-full bg-slate-200" />
              </div>
              <div className="h-28 rounded-xl bg-slate-100" />
              <div className="grid grid-cols-5 gap-1.5">
                {[1, 2, 3, 4, 5].map((i) => (
                  <div key={i} className="h-10 rounded-lg bg-slate-100" />
                ))}
              </div>
              <div className="h-16 rounded-lg bg-slate-100" />
            </div>
          ))}
        </div>
      )}

      {/* Empty Filter State */}
      {!loading && data && filteredPicks.length === 0 && (
        <div className="rounded-2xl border border-slate-200 bg-white p-10 text-center shadow-sm">
          <Sparkles className="w-8 h-8 text-slate-400 mx-auto" />
          <p className="mt-3 text-sm font-medium text-slate-700">
            No candidates match the current filter.
          </p>
          <button
            type="button"
            onClick={() => setOnlyAligned(false)}
            className="mt-3 text-xs font-semibold text-emerald-600 hover:underline"
          >
            Show all validated picks
          </button>
        </div>
      )}

      {/* Picks Grid */}
      {filteredPicks.length > 0 && (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-5">
          {filteredPicks.map((pick) => (
            <SwingPickCard
              key={pick.symbol}
              pick={pick}
              onSelectSymbol={onSelectSymbol}
            />
          ))}
        </div>
      )}
    </div>
  )
}

import React, { useCallback, useEffect, useState } from 'react'
import {
  Activity,
  BrainCircuit,
  CandlestickChart,
  Flame,
  SearchCode,
} from 'lucide-react'
import { api } from './api/client'
import NiftyBanner from './components/NiftyBanner'
import TopSwingPicks from './components/TopSwingPicks'
import StockAnalyzer from './components/StockAnalyzer'

export default function App() {
  const [activeTab, setActiveTab] = useState('picks')
  const [health, setHealth] = useState(null)
  const [universe, setUniverse] = useState([])
  const [regime, setRegime] = useState(null)
  const [picksData, setPicksData] = useState(null)
  const [picksLoading, setPicksLoading] = useState(true)
  const [picksError, setPicksError] = useState(null)
  const [selectedSymbol, setSelectedSymbol] = useState('RELIANCE')

  const loadTopPicks = useCallback(async (forceRefresh = false) => {
    setPicksLoading(true)
    setPicksError(null)
    try {
      const res = await api.getTopSwingPicks(6, forceRefresh)
      setPicksData(res)
      if (res.market_regime) {
        setRegime(res.market_regime)
      }
    } catch (err) {
      setPicksError(err.message || 'Could not fetch NSE swing picks')
    } finally {
      setPicksLoading(false)
    }
  }, [])

  useEffect(() => {
    api.getHealth().then(setHealth).catch(() => {})
    api.getUniverse().then(setUniverse).catch(() => {})
    api.getMarketRegime(false).then(setRegime).catch(() => {})
    loadTopPicks(false)
  }, [loadTopPicks])

  const handleOpenAnalyzer = (symbol) => {
    setSelectedSymbol(symbol)
    setActiveTab('analyzer')
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  return (
    <div className="min-h-screen flex flex-col">
      {/* Top Navigation Bar */}
      <header className="sticky top-0 z-30 border-b border-slate-200/80 bg-white/85 backdrop-blur-md">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
          {/* Brand */}
          <div className="flex items-center gap-3">
            <div className="h-9 w-9 rounded-xl bg-gradient-to-br from-emerald-500 to-teal-500 flex items-center justify-center shadow-sm shadow-emerald-500/25">
              <CandlestickChart className="w-5 h-5 text-white" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-base sm:text-lg font-extrabold tracking-tight text-slate-900">
                  NSE Swing Pulse
                </h1>
                <span className="hidden sm:inline-flex rounded-md bg-emerald-50 border border-emerald-200 px-1.5 py-0.5 text-[10px] font-mono font-semibold text-emerald-700">
                  1–7D · 3–6%
                </span>
              </div>
              <p className="text-[11px] text-slate-500 hidden sm:block">
                Indian Equity Swing Desk · Technicals × News × Gemini Verification
              </p>
            </div>
          </div>

          {/* Tab Switcher */}
          <nav className="flex items-center rounded-xl border border-slate-200 bg-slate-100/80 p-1">
            <button
              type="button"
              onClick={() => setActiveTab('picks')}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-xs font-semibold transition-all ${
                activeTab === 'picks'
                  ? 'bg-white text-emerald-700 shadow-sm ring-1 ring-slate-200/80'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              <Flame className="w-3.5 h-3.5" />
              Top Swing Picks
            </button>
            <button
              type="button"
              onClick={() => setActiveTab('analyzer')}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-xs font-semibold transition-all ${
                activeTab === 'analyzer'
                  ? 'bg-white text-emerald-700 shadow-sm ring-1 ring-slate-200/80'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              <SearchCode className="w-3.5 h-3.5" />
              Stock Analyzer
            </button>
          </nav>

          {/* Right: Gemini Engine Status */}
          <div className="hidden md:flex items-center gap-2">
            <div
              className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-[11px] font-medium ${
                health?.gemini_enabled
                  ? 'border-sky-200 bg-sky-50 text-sky-700'
                  : 'border-slate-200 bg-slate-100 text-slate-600'
              }`}
              title={
                health?.gemini_enabled
                  ? `Connected to ${health.gemini_model}`
                  : 'Set GEMINI_API_KEY in backend/.env to enable Gemini AI Verification Agent'
              }
            >
              <BrainCircuit className="w-3.5 h-3.5" />
              {health?.gemini_enabled ? `Gemini AI (${health.gemini_model})` : 'Quant Fallback Mode'}
            </div>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 py-6 space-y-6">
        {/* Persistent Nifty 50 Trend Filter Guardrail */}
        <NiftyBanner regime={regime} loading={picksLoading && !regime} />

        {/* Active View */}
        {activeTab === 'picks' ? (
          <TopSwingPicks
            data={picksData}
            loading={picksLoading}
            error={picksError}
            onRefresh={loadTopPicks}
            onSelectSymbol={handleOpenAnalyzer}
          />
        ) : (
          <StockAnalyzer initialSymbol={selectedSymbol} universe={universe} />
        )}
      </main>

      {/* Footer Disclaimer */}
      <footer className="border-t border-slate-200/80 bg-white/70 py-4 mt-8">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 flex flex-col sm:flex-row items-center justify-between gap-2 text-[11px] text-slate-500">
          <div className="flex items-center gap-1.5">
            <Activity className="w-3.5 h-3.5 text-emerald-600" />
            <span>
              Market data via Yahoo Finance (.NS) · Indicators via pandas-ta · News via Moneycontrol, Economic Times & Web Search
            </span>
          </div>
          <span>Educational swing trading tool — not SEBI-registered investment advice. Always honor stop-losses.</span>
        </div>
      </footer>
    </div>
  )
}

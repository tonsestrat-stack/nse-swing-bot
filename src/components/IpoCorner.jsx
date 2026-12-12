import React, { useMemo, useState } from 'react'
import {
  AlertCircle,
  CheckCircle2,
  ExternalLink,
  Globe2,
  Landmark,
  Newspaper,
  RefreshCw,
  Rocket,
  ShieldAlert,
  Sparkles,
} from 'lucide-react'

export default function IpoCorner({ data, loading, error, onRefresh }) {
  const [statusFilter, setStatusFilter] = useState('ALL')
  const [segmentFilter, setSegmentFilter] = useState('ALL')

  const filteredIpos = useMemo(() => {
    let list = data?.featured_ipos || []
    if (statusFilter !== 'ALL') {
      list = list.filter((i) => i.status === statusFilter)
    }
    if (segmentFilter !== 'ALL') {
      list = list.filter((i) => i.segment === segmentFilter)
    }
    return list
  }, [data, statusFilter, segmentFilter])

  const statusStyles = {
    OPEN: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    UPCOMING: 'bg-sky-50 text-sky-700 border-sky-200',
    LISTED_RECENTLY: 'bg-violet-50 text-violet-700 border-violet-200',
    WATCHLIST: 'bg-slate-100 text-slate-700 border-slate-200',
  }

  const outlookStyles = {
    POSITIVE: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    NEUTRAL: 'bg-amber-50 text-amber-700 border-amber-200',
    CAUTIOUS: 'bg-rose-50 text-rose-700 border-rose-200',
  }

  return (
    <div className="space-y-6">
      {/* IPO Market & Listing Environment Banner */}
      <div className="rounded-2xl border border-slate-200/90 bg-white p-5 shadow-sm shadow-slate-200/50 space-y-3">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <div className="h-9 w-9 rounded-xl bg-sky-50 border border-sky-200 flex items-center justify-center">
              <Rocket className="w-4 h-4 text-sky-600" />
            </div>
            <div>
              <h2 className="text-sm sm:text-base font-bold text-slate-900">
                IPO Corner — NSE / BSE Mainboard & SME Desk
              </h2>
              <p className="text-xs text-slate-500">
                Live Indian IPO launches, subscription/GMP buzz, listing outlook & SEBI DRHP tracker
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={() => onRefresh(true)}
            disabled={loading}
            className="inline-flex items-center gap-1.5 rounded-lg border border-sky-200 bg-sky-50 hover:bg-sky-100 disabled:opacity-50 px-3 py-1.5 text-xs font-semibold text-sky-700 transition-colors self-start sm:self-auto"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
            {loading ? 'Refreshing IPOs...' : 'Refresh IPO Feed'}
          </button>
        </div>

        {data?.ipo_environment_note && (
          <div className="rounded-xl border border-sky-100 bg-sky-50/60 px-4 py-2.5 flex items-start gap-2.5 text-xs text-slate-700 leading-relaxed">
            <Globe2 className="w-4 h-4 text-sky-600 shrink-0 mt-0.5" />
            <div>
              <span className="font-semibold text-slate-900">Listing Climate: </span>
              {data.ipo_environment_note}
            </div>
          </div>
        )}
      </div>

      {/* Filters */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200/90 bg-white px-4 py-3 shadow-sm shadow-slate-200/40">
        <div className="flex flex-wrap items-center gap-1.5">
          {[
            { id: 'ALL', label: 'All Statuses' },
            { id: 'OPEN', label: 'Open Now' },
            { id: 'UPCOMING', label: 'Upcoming / DRHP' },
            { id: 'LISTED_RECENTLY', label: 'Recent Listings' },
          ].map((tab) => (
            <button
              key={tab.id}
              type="button"
              onClick={() => setStatusFilter(tab.id)}
              className={`rounded-lg border px-2.5 py-1 text-xs font-medium transition-colors ${
                statusFilter === tab.id
                  ? 'border-emerald-300 bg-emerald-50 text-emerald-700'
                  : 'border-slate-200 bg-slate-50 text-slate-600 hover:bg-slate-100 hover:text-slate-900'
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>

        <div className="flex items-center gap-1.5">
          {['ALL', 'MAINBOARD', 'SME'].map((seg) => (
            <button
              key={seg}
              type="button"
              onClick={() => setSegmentFilter(seg)}
              className={`rounded-lg border px-2.5 py-1 text-xs font-medium transition-colors ${
                segmentFilter === seg
                  ? 'border-sky-300 bg-sky-50 text-sky-700'
                  : 'border-slate-200 bg-slate-50 text-slate-600 hover:bg-slate-100 hover:text-slate-900'
              }`}
            >
              {seg === 'ALL' ? 'All Segments' : seg}
            </button>
          ))}
        </div>
      </div>

      {/* Error State */}
      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 flex items-start gap-3 text-sm text-rose-800">
          <AlertCircle className="w-5 h-5 text-rose-600 shrink-0 mt-0.5" />
          <div>
            <div className="font-semibold text-rose-900">Unable to load IPO Corner</div>
            <p className="mt-0.5 text-xs text-rose-700">{error}</p>
          </div>
        </div>
      )}

      {/* Loading Skeletons */}
      {loading && !data && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          {[1, 2, 3, 4].map((n) => (
            <div key={n} className="rounded-2xl border border-slate-200 bg-white p-5 space-y-3 animate-pulse shadow-sm">
              <div className="h-5 w-48 rounded bg-slate-200" />
              <div className="h-16 rounded-xl bg-slate-100" />
              <div className="h-12 rounded-xl bg-slate-100" />
            </div>
          ))}
        </div>
      )}

      {/* Featured IPO Cards */}
      {!loading && data && filteredIpos.length === 0 && (
        <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center shadow-sm">
          <Landmark className="w-8 h-8 text-slate-400 mx-auto" />
          <p className="mt-2 text-sm font-medium text-slate-700">
            No featured IPOs match this filter right now. Check the live IPO feed below or reset filters.
          </p>
          <button
            type="button"
            onClick={() => {
              setStatusFilter('ALL')
              setSegmentFilter('ALL')
            }}
            className="mt-2.5 text-xs font-semibold text-emerald-600 hover:underline"
          >
            Show all IPOs
          </button>
        </div>
      )}

      {filteredIpos.length > 0 && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          {filteredIpos.map((ipo, idx) => (
            <article
              key={`${ipo.company_name}-${idx}`}
              className="flex flex-col rounded-2xl border border-slate-200/90 bg-white shadow-sm shadow-slate-200/50 hover:border-slate-300 hover:shadow-md transition-all overflow-hidden"
            >
              <div className="p-5 flex-1 flex flex-col gap-3.5">
                {/* Header */}
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <div className="flex flex-wrap items-center gap-1.5 mb-1.5">
                      <span
                        className={`rounded-md border px-2 py-0.5 text-[10px] font-bold uppercase ${
                          statusStyles[ipo.status] || statusStyles.WATCHLIST
                        }`}
                      >
                        {ipo.status.replace('_', ' ')}
                      </span>
                      <span className="rounded-md border border-slate-200 bg-slate-50 px-2 py-0.5 text-[10px] font-semibold text-slate-600">
                        {ipo.segment}
                      </span>
                      <span
                        className={`rounded-md border px-2 py-0.5 text-[10px] font-semibold ${
                          outlookStyles[ipo.listing_outlook] || outlookStyles.NEUTRAL
                        }`}
                      >
                        Outlook: {ipo.listing_outlook}
                      </span>
                    </div>
                    <h3 className="text-base font-extrabold text-slate-900 leading-snug">
                      {ipo.company_name}
                    </h3>
                  </div>
                </div>

                {/* Key Metrics Chips (only shown when present in live news) */}
                {(ipo.price_band || ipo.issue_size || ipo.subscription_or_gmp_buzz) && (
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
                    {ipo.price_band && (
                      <div className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-2">
                        <div className="text-[9px] uppercase tracking-wider text-slate-500">Price Band</div>
                        <div className="mt-0.5 text-xs font-bold font-mono text-slate-900">{ipo.price_band}</div>
                      </div>
                    )}
                    {ipo.issue_size && (
                      <div className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-2">
                        <div className="text-[9px] uppercase tracking-wider text-slate-500">Issue Size</div>
                        <div className="mt-0.5 text-xs font-bold font-mono text-slate-900">{ipo.issue_size}</div>
                      </div>
                    )}
                    {ipo.subscription_or_gmp_buzz && (
                      <div className="rounded-lg border border-emerald-200 bg-emerald-50/70 px-2.5 py-2 sm:col-span-1">
                        <div className="text-[9px] uppercase tracking-wider text-emerald-700">Sub / GMP Buzz</div>
                        <div className="mt-0.5 text-xs font-semibold text-emerald-800 leading-tight">
                          {ipo.subscription_or_gmp_buzz}
                        </div>
                      </div>
                    )}
                  </div>
                )}

                <p className="text-xs leading-relaxed text-slate-600">{ipo.summary}</p>

                {/* Positives & Risks */}
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 pt-1">
                  {ipo.key_positives && ipo.key_positives.length > 0 && (
                    <div className="rounded-xl border border-emerald-100 bg-emerald-50/40 p-3 space-y-1.5">
                      <div className="flex items-center gap-1 text-[10px] font-bold uppercase tracking-wider text-emerald-700">
                        <CheckCircle2 className="w-3.5 h-3.5" /> Positives
                      </div>
                      <ul className="space-y-1">
                        {ipo.key_positives.map((p, i) => (
                          <li key={i} className="text-[11px] text-slate-700 leading-snug">
                            • {p}
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {ipo.key_risks && ipo.key_risks.length > 0 && (
                    <div className="rounded-xl border border-rose-100 bg-rose-50/40 p-3 space-y-1.5">
                      <div className="flex items-center gap-1 text-[10px] font-bold uppercase tracking-wider text-rose-700">
                        <ShieldAlert className="w-3.5 h-3.5" /> Watchouts
                      </div>
                      <ul className="space-y-1">
                        {ipo.key_risks.map((r, i) => (
                          <li key={i} className="text-[11px] text-slate-700 leading-snug">
                            • {r}
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
              </div>

              <div className="border-t border-slate-200/80 bg-slate-50/70 px-5 py-2.5 flex items-center justify-between text-[11px]">
                <span className="text-slate-500 truncate">
                  {ipo.source} · {ipo.published_at}
                </span>
                <a
                  href={ipo.url || '#'}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1 font-semibold text-sky-700 hover:text-sky-800 shrink-0"
                >
                  Read Coverage
                  <ExternalLink className="w-3 h-3" />
                </a>
              </div>
            </article>
          ))}
        </div>
      )}

      {/* Live IPO News & GMP Buzz Feed */}
      {data?.ipo_news_feed && data.ipo_news_feed.length > 0 && (
        <div className="rounded-2xl border border-slate-200/90 bg-white p-5 shadow-sm shadow-slate-200/50 space-y-4">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Newspaper className="w-4 h-4 text-sky-600" />
              <h3 className="text-sm font-bold text-slate-900">
                Live Indian IPO News, Allotment & GMP Buzz
              </h3>
            </div>
            <span className="inline-flex items-center gap-1 text-[11px] text-slate-500">
              <Sparkles className="w-3 h-3 text-emerald-600" />
              {data.ipo_news_feed.length} headlines
            </span>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {data.ipo_news_feed.map((item, idx) => (
              <a
                key={idx}
                href={item.url || '#'}
                target="_blank"
                rel="noopener noreferrer"
                className="group rounded-xl border border-slate-200/80 bg-slate-50/70 hover:bg-white hover:border-slate-300 hover:shadow-sm p-3.5 transition-all flex flex-col justify-between gap-2"
              >
                <div>
                  <div className="flex items-center justify-between gap-2 mb-1">
                    <span className="text-[10px] font-semibold text-sky-700 truncate">{item.source}</span>
                    <span className="text-[10px] text-slate-400 shrink-0">{item.published_at}</span>
                  </div>
                  <h4 className="text-xs font-semibold text-slate-900 group-hover:text-sky-700 leading-snug">
                    {item.title}
                  </h4>
                  {item.summary && (
                    <p className="mt-1 text-[11px] text-slate-600 line-clamp-2 leading-relaxed">
                      {item.summary}
                    </p>
                  )}
                </div>
                <div className="flex items-center justify-end text-[10px] font-medium text-slate-500 group-hover:text-sky-600">
                  Open Article <ExternalLink className="w-3 h-3 ml-1" />
                </div>
              </a>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}

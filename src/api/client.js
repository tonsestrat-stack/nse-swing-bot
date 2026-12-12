const API_BASE = '/api'

async function request(path) {
  const res = await fetch(`${API_BASE}${path}`)
  if (!res.ok) {
    let detail = `Request failed (${res.status})`
    try {
      const data = await res.json()
      if (data?.detail) detail = data.detail
    } catch {
      // ignore json parse error
    }
    throw new Error(detail)
  }
  return res.json()
}

export const api = {
  getHealth: () => request('/health'),
  getUniverse: () => request('/universe'),
  getMarketRegime: (refresh = false) => request(`/market-regime?refresh=${refresh}`),
  getTopSwingPicks: (limit = 6, refresh = false) =>
    request(`/picks?limit=${limit}&refresh=${refresh}`),
  analyzeStock: (symbol, refresh = false) =>
    request(`/analyze/${encodeURIComponent(symbol.trim())}?refresh=${refresh}`),
}

export function formatINR(val, decimals = 2) {
  if (val === null || val === undefined || Number.isNaN(Number(val))) return '—'
  return `₹${Number(val).toLocaleString('en-IN', {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  })}`
}

export function formatPct(val, showSign = true) {
  if (val === null || val === undefined || Number.isNaN(Number(val))) return '—'
  const num = Number(val)
  const sign = showSign && num > 0 ? '+' : ''
  return `${sign}${num.toFixed(2)}%`
}

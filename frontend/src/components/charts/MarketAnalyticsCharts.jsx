import { BarChart3, ShieldAlert, TrendingUp } from 'lucide-react'
import { formatCurrency } from '../../utils/formatters'

/**
 * Animated comparative horizontal bar chart for Strategy A ranked markets.
 * Renders strictly from actual backend recommendations.
 */
export function MarketComparisonBarChart({ recommendations = [] }) {
  const items = Array.isArray(recommendations) ? recommendations.slice(0, 6) : []
  if (items.length === 0) return null

  return (
    <div
      data-testid="market-comparison-chart"
      className="rounded-2xl border border-[#D8E6DF] bg-white p-4 sm:p-5 shadow-2xs"
    >
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <BarChart3 className="size-4 text-[#087A5B]" aria-hidden="true" />
          <h3 className="text-sm font-semibold text-[#07372F]">
            Suitability &amp; Evidence Comparison
          </h3>
        </div>
        <div className="flex items-center gap-3 text-[11px] text-[#64756D]">
          <span className="inline-flex items-center gap-1">
            <span className="size-2 rounded-full bg-[#087A5B]" /> Market Fit
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="size-2 rounded-full bg-teal-400" /> Evidence Coverage
          </span>
        </div>
      </div>

      <div className="space-y-3">
        {items.map((rec, idx) => {
          const fitPct = Math.round(Math.max(0, Math.min(1, Number(rec.overall_suitability_score || 0))) * 100)
          const evPct = Math.round(Math.max(0, Math.min(1, Number(rec.evidence_coverage || 0))) * 100)
          return (
            <div key={rec.location || idx} className="space-y-1">
              <div className="flex items-center justify-between text-xs">
                <span className="font-semibold text-[#172923]">
                  #{rec.rank || idx + 1} {rec.location}
                  {rec.is_mandatory ? ' (Mandatory)' : ''}
                </span>
                <span className="text-[11px] text-[#64756D] tabular-nums">
                  Fit {fitPct}% · Evidence {evPct}%
                </span>
              </div>
              <div className="space-y-1">
                <div className="h-2 w-full overflow-hidden rounded-full bg-[#E8F5EF]">
                  <div
                    className="h-full rounded-full bg-gradient-to-r from-[#087A5B] to-[#00A878] transition-all duration-700"
                    style={{ width: `${Math.max(4, fitPct)}%` }}
                  />
                </div>
                <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-100">
                  <div
                    className="h-full rounded-full bg-teal-400 transition-all duration-700"
                    style={{ width: `${Math.max(2, evPct)}%` }}
                  />
                </div>
              </div>
            </div>
          )
        })}
      </div>
    </div>
  )
}

/**
 * Financial & Unit-Margin Benchmark Bar Visualizer for Strategy B.
 * Explicitly flags unverified export margins so origin spreads are never misrepresented.
 */
export function FinancialEconomicsChart({ landedCost = null }) {
  if (!landedCost) return null
  const currency = landedCost.source_currency || landedCost.target_currency || 'INR'
  const mfg = Number(landedCost.unit_manufacturing_cost)
  const wholesale = Number(landedCost.wholesale_reference_price)
  const retail = Number(landedCost.retail_reference_price)

  const bars = [
    { label: 'Unit Mfg Cost', val: Number.isFinite(mfg) ? mfg : null, color: 'bg-slate-600' },
    { label: 'Wholesale Reference', val: Number.isFinite(wholesale) ? wholesale : null, color: 'bg-teal-600' },
    { label: 'Retail Reference', val: Number.isFinite(retail) ? retail : null, color: 'bg-[#087A5B]' },
  ].filter((b) => b.val !== null && b.val > 0)

  if (bars.length === 0) return null
  const maxVal = Math.max(...bars.map((b) => b.val), 1)

  return (
    <div
      data-testid="financial-economics-chart"
      className="rounded-2xl border border-[#D8E6DF] bg-white p-4 sm:p-5 shadow-2xs"
    >
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <TrendingUp className="size-4 text-[#087A5B]" aria-hidden="true" />
          <h3 className="text-sm font-semibold text-[#07372F]">
            Origin Cost-to-Price Spread ({currency})
          </h3>
        </div>
        {landedCost.export_net_margin_verified ? (
          <span className="rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 text-[10px] font-semibold text-emerald-700">
            Export Landed Margin Verified
          </span>
        ) : (
          <span className="inline-flex items-center gap-1 rounded-full border border-amber-200 bg-amber-50 px-2.5 py-0.5 text-[10px] font-semibold text-amber-800">
            <ShieldAlert className="size-3" aria-hidden="true" />
            Ex-Factory Spread Only (Freight/Duties Unverified)
          </span>
        )}
      </div>

      <div className="space-y-3">
        {bars.map((bar) => {
          const pct = Math.round((bar.val / maxVal) * 100)
          return (
            <div key={bar.label} className="space-y-1">
              <div className="flex items-center justify-between text-xs">
                <span className="font-medium text-[#172923]">{bar.label}</span>
                <span className="font-semibold text-[#07372F] tabular-nums">
                  {formatCurrency(bar.val, currency)}
                </span>
              </div>
              <div className="h-2.5 w-full overflow-hidden rounded-full bg-slate-100">
                <div
                  className={`h-full rounded-full ${bar.color} transition-all duration-700`}
                  style={{ width: `${Math.max(6, pct)}%` }}
                />
              </div>
            </div>
          )
        })}
      </div>
    </div>
  )
}

/**
 * Portfolio Track Comparison Bars for Strategy B (preserves backend rank order).
 */
export function OpportunityPortfolioChart({ tracks = [] }) {
  if (!Array.isArray(tracks) || tracks.length === 0) return null

  return (
    <div
      data-testid="opportunity-portfolio-chart"
      className="rounded-2xl border border-[#D8E6DF] bg-white p-4 sm:p-5 shadow-2xs"
    >
      <div className="mb-3 flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <BarChart3 className="size-4 text-[#087A5B]" aria-hidden="true" />
          <h3 className="text-sm font-semibold text-[#07372F]">
            Strategy B Portfolio Composite Score Ranking
          </h3>
        </div>
        <span className="text-[11px] text-[#64756D]">Ranked by backend evidence &amp; economics</span>
      </div>
      <div className="space-y-2.5">
        {tracks.map((track, idx) => {
          const pct = Math.round(Math.max(0, Math.min(1, Number(track.composite_score || 0))) * 100)
          return (
            <div key={track.track_key || idx} className="space-y-1">
              <div className="flex items-center justify-between gap-2 text-xs">
                <span className="truncate font-semibold text-[#172923]">
                  Track #{track.rank || idx + 1} · {String(track.track_key || '').replace(/_/g, ' ')}
                </span>
                <span className="shrink-0 font-semibold text-[#087A5B] tabular-nums">
                  {pct}% · {track.suitability}
                </span>
              </div>
              <div className="h-2 w-full overflow-hidden rounded-full bg-[#E8F5EF]">
                <div
                  className="h-full rounded-full bg-gradient-to-r from-[#064B3C] via-[#087A5B] to-[#00A878] transition-all duration-700"
                  style={{ width: `${Math.max(6, pct)}%` }}
                />
              </div>
            </div>
          )
        })}
      </div>
    </div>
  )
}

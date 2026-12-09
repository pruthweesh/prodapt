import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  AlertTriangle,
  BookOpen,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Compass,
  Lock,
  ShieldCheck,
  Sparkles,
} from 'lucide-react'
import {
  extractVerifiedMapMarkers,
  formatScore,
  translateTechnicalLabel,
} from '../../utils/formatters'
import { AgentResultCard } from '../agents/AgentResultCard'
import {
  FinancialEconomicsChart,
  MarketComparisonBarChart,
  OpportunityPortfolioChart,
} from '../charts/MarketAnalyticsCharts'
import { Card } from '../common/Card'
import { InfoPopover, METRIC_INFO_COPY } from '../common/InfoPopover'
import { StatusBadge } from '../common/StatusBadge'
import { GeoIntelligenceMap } from '../map/GeoIntelligenceMap'
import { GlobalMarketAtlas } from '../map/GlobalMarketAtlas'
import { LocationMap } from '../map/LocationMap'

function SectionTitleWithInfo({ title, infoKey }) {
  const copy = METRIC_INFO_COPY[infoKey]
  return (
    <span className="inline-flex items-center gap-1.5">
      <span>{title}</span>
      {copy && <InfoPopover {...copy} />}
    </span>
  )
}

export function StrategyResultsView({
  jobId,
  product,
  strategy,
  resultsData,
}) {
  const [showTechnicalAgents, setShowTechnicalAgents] = useState(false)

  const byAgent = useMemo(() => {
    const map = {}
    for (const row of resultsData?.agents || []) {
      map[row.agent_name] = row.output_data || {}
    }
    return map
  }, [resultsData])

  const profilerOut = byAgent.product_profiler || {}
  const locOut = byAgent.location_recommender || {}
  const culturalOut = byAgent.cultural_analyst || {}
  const geoOut = byAgent.geo_intelligence || {}
  const analogOut = byAgent.success_analog_advisor || {}
  const creativeOut = byAgent.creative_modifier || {}
  const visualOut = byAgent.visual_adaptation || {}
  const complianceOut = byAgent.compliance_validator || {}
  const riskOut = byAgent.risk_simulator || {}
  const growthOut = byAgent.business_growth_optimizer || {}

  const effectiveStrategy =
    strategy || locOut.expansion_strategy || 'DISCOVER_BEST_MARKETS'
  const isMandatory = effectiveStrategy === 'MANDATORY_TARGET_LOCATION'

  const recs = Array.isArray(locOut.recommendations) ? locOut.recommendations : []
  const topRec = recs[0] || null
  const preferredCount = recs.filter((r) => r.selection_type === 'PREFERRED' || r.is_mandatory).length
  const discoveredCount = recs.filter((r) => r.selection_type === 'AI_DISCOVERED').length

  const mapMarkers = useMemo(
    () => extractVerifiedMapMarkers({ geoOutput: geoOut, locationOutput: locOut }),
    [geoOut, locOut],
  )

  const osmLocations = useMemo(
    () =>
      mapMarkers.map((m) => ({
        id: m.id,
        label: m.title,
        state: m.state,
        city: m.city,
        latitude: m.latitude,
        longitude: m.longitude,
        overallScore: m.overallScore,
        whySelected: m.whySelected,
      })),
    [mapMarkers],
  )

  const targetLocationName =
    topRec?.location ||
    culturalOut.target_location ||
    geoOut.target_location ||
    'Selected Target Market'

  const allRisks = [
    ...(Array.isArray(riskOut.key_risks) ? riskOut.key_risks.map((r) => r.risk_title || r.description) : []),
    ...(Array.isArray(growthOut.business_risks) ? growthOut.business_risks : []),
  ].filter(Boolean)

  const domainLabel =
    growthOut.product_domain ||
    profilerOut?.product_profile?.category ||
    product?.category ||
    ''

  const synthesizedRecs = Array.isArray(growthOut.synthesized_recommendations)
    ? growthOut.synthesized_recommendations
    : []
  const distChannels = Array.isArray(growthOut.distribution_strategy)
    ? growthOut.distribution_strategy
    : []
  const keepUnchangedList = Array.isArray(growthOut.keep_unchanged)
    ? growthOut.keep_unchanged
    : []

  const changeRecommendedItems = synthesizedRecs.filter(
    (r) => r.action_disposition === 'CHANGE_RECOMMENDED',
  )
  const optionalValidationItems = synthesizedRecs.filter(
    (r) =>
      r.action_disposition === 'OPTIONAL_NEEDS_VALIDATION' ||
      (!r.action_disposition && r.suitability !== 'NOT_RECOMMENDED'),
  )
  const keepAsIsRecItems = synthesizedRecs.filter(
    (r) => r.action_disposition === 'KEEP_AS_IS',
  )
  const notRecommendedItems = [
    ...synthesizedRecs.filter(
      (r) =>
        r.action_disposition === 'NOT_RECOMMENDED' ||
        r.suitability === 'NOT_RECOMMENDED',
    ),
    ...distChannels
      .filter(
        (d) =>
          d.action_disposition === 'NOT_RECOMMENDED' ||
          d.suitability === 'NOT_RECOMMENDED',
      )
      .map((d) => ({
        title: d.title || `Avoid ${(d.channel || 'Channel').replace(/_/g, ' ')}`,
        what_to_do: d.what_to_do || d.reason,
        why_recommended: d.why_recommended || d.reason,
        confidence: d.confidence,
        action_disposition: 'NOT_RECOMMENDED',
      })),
  ]

  const allExternalSources = useMemo(() => {
    const seen = new Set()
    const list = []
    for (const row of resultsData?.agents || []) {
      const ext = row?.output_data?.external_research_notes
      for (const s of ext?.sources || []) {
        if (s?.url && !seen.has(s.url)) {
          seen.add(s.url)
          list.push({
            title: s.title || s.publisher || s.url,
            url: s.url,
            publisher: s.publisher,
            qualityLabel: s.quality_label,
            freshness: s.freshness_status,
            verification: s.verification_state,
          })
        }
      }
    }
    return list
  }, [resultsData])

  const hasBusinessDecisionsSection =
    synthesizedRecs.length > 0 ||
    distChannels.length > 0 ||
    keepUnchangedList.length > 0 ||
    Boolean(growthOut.overall_business_assessment)

  return (
    <div className="space-y-6">
      {!isMandatory ? (
        /* ================= STRATEGY A: DISCOVER BEST MARKETS ================= */
        <div className="space-y-6" data-testid="strategy-a-results">
          <Card
            title="Market Discovery Summary"
            subtitle={`Product analysed: ${product?.name || profilerOut?.product_profile?.name || 'Product'}`}
            action={
              <Link
                to={`/playbook?jobId=${encodeURIComponent(jobId)}`}
                className="inline-flex items-center gap-1.5 rounded-lg bg-[#087A5B] px-3.5 py-2 text-xs font-semibold text-white hover:bg-[#06634A]"
              >
                <BookOpen className="size-3.5" />
                Open Expansion Playbook
              </Link>
            }
          >
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5">
                <div className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                  <SectionTitleWithInfo title="Best-Supported Opportunity" infoKey="marketOpportunity" />
                </div>
                <div className="mt-1 text-base font-bold text-slate-900">
                  {topRec ? topRec.location : 'Insufficient Evidence'}
                </div>
                <p className="mt-1 text-xs text-slate-600">
                  {topRec?.overall_suitability_score != null
                    ? `Fit Score: ${formatScore(topRec.overall_suitability_score)}`
                    : 'Qualitative candidate (unscored until local KB evidence is added)'}
                </p>
              </div>

              <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5">
                <div className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                  Markets Evaluated
                </div>
                <div className="mt-1 text-base font-bold text-slate-900">{recs.length} Locations</div>
                <p className="mt-1 text-xs text-[#64756D]">
                  {preferredCount} preferred • {discoveredCount} AI-suggested
                </p>
              </div>

              <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5">
                <div className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                  <SectionTitleWithInfo title="Evidence Confidence" infoKey="evidenceConfidence" />
                </div>
                <div className="mt-1.5">
                  <StatusBadge value={locOut.confidence || growthOut.confidence || 'INSUFFICIENT'} />
                </div>
                <p className="mt-1.5 text-[11px] text-slate-500">
                  Confidence measures source backing, not guaranteed revenue.
                </p>
              </div>

              <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5">
                <div className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                  Key Risks Highlighted
                </div>
                <div className="mt-1 text-base font-bold text-slate-900">{allRisks.length} Flagged</div>
                <p className="mt-1 truncate text-xs text-slate-600">
                  {allRisks[0] || 'Review regional assumptions below'}
                </p>
              </div>
            </div>
          </Card>

          {/* Side-by-side Location Comparison Table */}
          <Card
            title="Market Comparison & Recommendations"
            subtitle="Separating verified suitability indicators, AI-discovered markets, and missing evidence"
          >
            {recs.length === 0 ? (
              <p className="text-xs text-slate-500">
                No locations were returned. Upload Knowledge Base sources or specify target regions to evaluate.
              </p>
            ) : (
              <div className="space-y-5">
                <MarketComparisonBarChart recommendations={recs} />
                <div className="overflow-x-auto">
                  <table className="w-full min-w-[680px] border-collapse text-left text-xs">
                    <thead>
                      <tr className="border-b border-slate-200 text-slate-500">
                        <th className="py-2 pr-3 font-semibold">Location</th>
                        <th className="py-2 px-3 font-semibold">Source</th>
                        <th className="py-2 px-3 font-semibold">
                          <SectionTitleWithInfo title="Market Opportunity" infoKey="marketOpportunity" />
                        </th>
                        <th className="py-2 px-3 font-semibold">
                          <SectionTitleWithInfo title="Success Confidence" infoKey="successConfidence" />
                        </th>
                        <th className="py-2 px-3 font-semibold">
                          <SectionTitleWithInfo title="Cultural & Reg Notes" infoKey="culturalFit" />
                        </th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {recs.map((rec) => (
                        <tr key={rec.location} className="align-top">
                          <td className="py-3 pr-3 font-semibold text-slate-900">
                            <div>
                              #{rec.rank} {rec.location}
                            </div>
                            {Array.isArray(rec.suggested_cities) && rec.suggested_cities.length > 0 && (
                              <div className="mt-0.5 text-[11px] font-normal text-slate-500">
                                Cities: {rec.suggested_cities.join(', ')}
                              </div>
                            )}
                          </td>
                          <td className="py-3 px-3">
                            <span className="inline-flex items-center gap-1">
                              <StatusBadge
                                value={
                                  rec.selection_type === 'AI_DISCOVERED'
                                    ? 'AI-Discovered'
                                    : rec.is_mandatory
                                      ? 'Mandatory'
                                      : 'Preferred'
                                }
                              />
                              {rec.selection_type === 'AI_DISCOVERED' && (
                                <InfoPopover {...METRIC_INFO_COPY.aiDiscoveredLocation} />
                              )}
                            </span>
                          </td>
                          <td className="py-3 px-3 text-slate-700">
                            {rec.overall_suitability_score != null ? (
                              <span className="font-semibold">{formatScore(rec.overall_suitability_score)}</span>
                            ) : (
                              <span className="text-amber-700">Insufficient data to score</span>
                            )}
                          </td>
                          <td className="py-3 px-3">
                            <StatusBadge value={rec.confidence} />
                          </td>
                          <td className="py-3 px-3 text-slate-600">{rec.why_selected}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                {/* Detailed Market Cards */}
                <div className="grid gap-4 lg:grid-cols-2">
                  {recs.map((rec) => (
                    <article
                      key={`card-${rec.location}`}
                      className="rounded-xl border border-slate-200 bg-white p-4 space-y-3 text-xs"
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <div className="flex items-center gap-2">
                            <Compass className="size-4 text-[#087A5B]" />
                            <h4 className="text-sm font-bold text-slate-900">
                              #{rec.rank} {rec.location}
                            </h4>
                          </div>
                          <p className="mt-1 text-slate-600">{rec.why_selected}</p>
                        </div>
                        <StatusBadge value={rec.confidence} />
                      </div>

                      {Array.isArray(rec.market_dimensions) && rec.market_dimensions.length > 0 && (
                        <div>
                          <div className="font-semibold text-slate-700">7-Dimension International Evaluation</div>
                          <div className="mt-1.5 grid gap-1.5 sm:grid-cols-2">
                            {rec.market_dimensions.map((dim) => (
                              <div key={dim.dimension} className="rounded-lg border border-[#DCE8E1] bg-[#F5FAF7] p-2">
                                <div className="flex items-center justify-between gap-1">
                                  <span className="font-semibold text-[#07372F]">{dim.label}</span>
                                  <StatusBadge value={dim.status} />
                                </div>
                                <p className="mt-0.5 text-[11px] text-slate-600">{dim.summary}</p>
                              </div>
                            ))}
                          </div>
                        </div>
                      )}

                      {rec.cultural_considerations?.length > 0 && (
                        <div>
                          <div className="font-semibold text-slate-700">Cultural & Consumer Fit</div>
                          <ul className="mt-1 list-disc pl-4 space-y-0.5 text-slate-600">
                            {rec.cultural_considerations.slice(0, 3).map((item, idx) => (
                              <li key={idx}>{item}</li>
                            ))}
                          </ul>
                        </div>
                      )}

                      {rec.distribution_considerations?.length > 0 && (
                        <div>
                          <div className="font-semibold text-slate-700">Distribution & Channels</div>
                          <ul className="mt-1 list-disc pl-4 space-y-0.5 text-slate-600">
                            {rec.distribution_considerations.slice(0, 2).map((item, idx) => (
                              <li key={idx}>{item}</li>
                            ))}
                          </ul>
                        </div>
                      )}

                      {rec.risks?.length > 0 && (
                        <div>
                          <div className="font-semibold text-rose-700">Main Challenges & Risks</div>
                          <ul className="mt-1 list-disc pl-4 space-y-0.5 text-slate-600">
                            {rec.risks.slice(0, 2).map((item, idx) => (
                              <li key={idx}>{item}</li>
                            ))}
                          </ul>
                        </div>
                      )}
                    </article>
                  ))}
                </div>
              </div>
            )}
          </Card>
        </div>
      ) : (
        /* ================= STRATEGY B: MANDATORY TARGET LOCATION ================= */
        <div className="space-y-6" data-testid="strategy-b-results">
          <Card
            title={`Target Market Launch Plan: ${targetLocationName}`}
            subtitle="Strategy B preserves your selected location and recommends targeted localization adaptations"
            action={
              <Link
                to={`/playbook?jobId=${encodeURIComponent(jobId)}`}
                className="inline-flex items-center gap-1.5 rounded-lg bg-[#087A5B] px-3.5 py-2 text-xs font-semibold text-white hover:bg-[#06634A]"
              >
                <BookOpen className="size-3.5" />
                Open Expansion Playbook
              </Link>
            }
          >
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <div className="rounded-xl border border-[#B7DFCE] bg-[#E8F5EF]/60 p-3.5">
                <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wide text-[#064B3C]">
                  <Lock className="size-3" />
                  <span>Mandatory Target</span>
                  <InfoPopover {...METRIC_INFO_COPY.mandatoryLocation} />
                </div>
                <div className="mt-1 text-base font-bold text-slate-900">{targetLocationName}</div>
                <p className="mt-1 text-xs text-slate-600">Fixed target market preserved</p>
              </div>

              <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5">
                <div className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                  Launch Readiness
                </div>
                <div className="mt-1.5">
                  <StatusBadge value={growthOut.launch_readiness || 'CONDITIONAL'} />
                </div>
                <p className="mt-1.5 text-xs text-slate-600">
                  Cultural compatibility:{' '}
                  {culturalOut.overall_cultural_compatibility ||
                    culturalOut.cultural_compatibility ||
                    'Verified locally'}
                </p>
              </div>

              <div className="min-w-0 rounded-xl border border-[#DCE8E1] bg-[#F5FAF7] p-3.5">
                <div className="text-[11px] font-semibold uppercase tracking-wide text-[#64756D]">
                  <SectionTitleWithInfo title="Evidence Confidence" infoKey="evidenceConfidence" />
                </div>
                <div className="mt-1.5">
                  <StatusBadge value={growthOut.confidence || culturalOut.confidence || 'INSUFFICIENT'} />
                </div>
                <p className="mt-1 break-words text-[11px] text-[#64756D]">
                  {growthOut.confidence === 'INSUFFICIENT'
                    ? 'Insufficient local documents; review with regional specialists'
                    : 'Grounded in retrieved market & compliance sources'}
                </p>
              </div>

              <div className="min-w-0 rounded-xl border border-[#DCE8E1] bg-[#F5FAF7] p-3.5">
                <div className="text-[11px] font-semibold uppercase tracking-wide text-[#64756D]">
                  Product Assessed
                </div>
                <div className="mt-1 break-words text-base font-bold text-[#07372F]">
                  {product?.name || profilerOut?.product_profile?.name || 'Product'}
                </div>
                <p className="mt-1 break-words text-xs text-[#64756D]">
                  {complianceOut.overall_compliance_status || complianceOut.overall_status
                    ? `Compliance: ${String(complianceOut.overall_compliance_status || complianceOut.overall_status).replace(/_/g, ' ')}`
                    : 'Ready for modification plan'}
                </p>
              </div>
            </div>

            {growthOut.overall_business_assessment && (
              <p className="mt-4 break-words rounded-xl border border-[#DCE8E1] bg-white p-4 text-xs leading-relaxed text-[#172923]">
                {growthOut.overall_business_assessment}
              </p>
            )}
          </Card>

          {growthOut.strategy_b_adaptation_proposal && (
            <Card
              title="Localization Proposal, Materials &amp; Cost Components"
              subtitle={`Evaluating keeping the original offering vs. adapting for ${targetLocationName}`}
            >
              <div className="grid gap-4 md:grid-cols-2 text-xs">
                <div className="rounded-xl border border-[#DCE8E1] bg-[#F5FAF7] p-4 space-y-2">
                  <div className="font-bold text-[#07372F]">Original Product vs. Localized Concept</div>
                  <p className="text-slate-700">
                    <span className="font-semibold">Keep original:</span>{' '}
                    {growthOut.strategy_b_adaptation_proposal.retain_original_collection}
                  </p>
                  <p className="text-slate-700">
                    <span className="font-semibold">Recommended concept:</span>{' '}
                    {growthOut.strategy_b_adaptation_proposal.proposed_product_concept}
                  </p>
                  <p className="text-slate-600">
                    <span className="font-semibold">Design direction:</span>{' '}
                    {growthOut.strategy_b_adaptation_proposal.design_direction}
                  </p>
                </div>

                <div className="rounded-xl border border-slate-200 bg-white p-4 space-y-2">
                  <div className="font-bold text-slate-900">Cost Components &amp; Pre-Investment Checks</div>
                  <p className="text-slate-600">
                    {growthOut.strategy_b_adaptation_proposal.pricing_honesty_note}
                  </p>
                  {Array.isArray(growthOut.strategy_b_adaptation_proposal.cost_and_pricing_components) && (
                    <ul className="list-disc pl-4 space-y-0.5 text-slate-700">
                      {growthOut.strategy_b_adaptation_proposal.cost_and_pricing_components.map((c, idx) => (
                        <li key={idx}>{c}</li>
                      ))}
                    </ul>
                  )}
                  {Array.isArray(growthOut.strategy_b_adaptation_proposal.validation_before_investment) && (
                    <div className="rounded-lg bg-amber-50 p-2.5 text-amber-900">
                      <span className="font-semibold">Validate before investment:</span>{' '}
                      {growthOut.strategy_b_adaptation_proposal.validation_before_investment.join(' ')}
                    </div>
                  )}
                </div>
              </div>
            </Card>
          )}

          {Array.isArray(growthOut.strategy_b_opportunity_portfolio) &&
            growthOut.strategy_b_opportunity_portfolio.length > 0 && (
              <Card
                title="Ranked Multi-Opportunity Portfolio (17-Criteria Strategy B Evaluation)"
                subtitle={`Evaluating continuing original, adapting original, co-creating a ${targetLocationName}-inspired collection, and complementary SKUs`}
              >
                <div className="mb-4">
                  <OpportunityPortfolioChart tracks={growthOut.strategy_b_opportunity_portfolio} />
                </div>
                <div className="grid gap-4 lg:grid-cols-2 text-xs">
                  {growthOut.strategy_b_opportunity_portfolio.map((opt) => (
                    <article
                      key={opt.track_key}
                      className={`rounded-xl border p-4 space-y-2.5 ${
                        opt.rank === 1
                          ? 'border-[#087A5B] bg-[#E8F5EF]/50'
                          : 'border-slate-200 bg-white'
                      }`}
                    >
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <div>
                          <div className="text-[11px] font-bold uppercase tracking-wide text-[#064B3C]">
                            Rank #{opt.rank} · Score {opt.composite_score}/100
                          </div>
                          <h4 className="mt-0.5 text-sm font-bold text-slate-900">{opt.title}</h4>
                        </div>
                        <div className="flex flex-wrap gap-1.5">
                          <StatusBadge value={opt.suitability} />
                          <StatusBadge value={`Ev: ${opt.evidence_confidence}`} />
                          <StatusBadge value={`Upside: ${opt.commercial_opportunity_potential}`} />
                        </div>
                      </div>
                      <p className="text-slate-700 leading-relaxed">{opt.summary}</p>
                      <div className="text-[11px] text-slate-600">
                        <span className="font-semibold text-slate-800">Cultural alignment:</span>{' '}
                        {opt.cultural_and_craft_alignment}
                      </div>
                      {Array.isArray(opt.what_to_change_or_build) && opt.what_to_change_or_build.length > 0 && (
                        <div>
                          <span className="font-semibold text-slate-800">Action plan:</span>{' '}
                          <span className="text-slate-600">{opt.what_to_change_or_build.join(' ')}</span>
                        </div>
                      )}
                    </article>
                  ))}
                </div>
              </Card>
            )}

          {growthOut.strategy_b_value_discovery && (
            <Card
              title="Target-Location Value Discovery"
              subtitle={`Regional resources, craft traditions, cultural heritage, commercial channels, manufacturing & logistics in ${targetLocationName}`}
            >
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 text-xs">
                {[
                  ['natural_resources', 'Natural Resources'],
                  ['traditional_craftsmanship', 'Traditional Craftsmanship'],
                  ['cultural_heritage', 'Cultural Heritage'],
                  ['commercial_opportunities', 'Commercial Opportunities'],
                  ['manufacturing_opportunities', 'Local Co-Production'],
                  ['logistics', 'Logistics & Trade Access'],
                ].map(([pkey, plabel]) => {
                  const p = growthOut.strategy_b_value_discovery[pkey]
                  if (!p) return null
                  return (
                    <div key={pkey} className="rounded-xl border border-slate-200 bg-white p-3.5 space-y-1.5">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-bold text-[#07372F]">{plabel}</span>
                        <StatusBadge value={p.status} />
                      </div>
                      <p className="text-slate-600">{p.assessment}</p>
                      {p.verification_step && (
                        <p className="text-[11px] text-amber-800 bg-amber-50 rounded px-2 py-1">
                          Next verify: {p.verification_step}
                        </p>
                      )}
                    </div>
                  )
                })}
              </div>
            </Card>
          )}

          {growthOut.landed_cost_model && (
            <Card
              title="Commercial Spreads & 17-Component Export Landed-Cost Model"
              subtitle="Separating supplied ex-factory spreads from unverified cross-border export margin inputs"
            >
              <div className="space-y-3 text-xs">
                <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                  <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                    <div className="text-[11px] text-slate-500">Manufacturing Cost</div>
                    <div className="font-bold text-slate-900">
                      {growthOut.landed_cost_model.unit_manufacturing_cost != null
                        ? `${growthOut.landed_cost_model.source_currency} ${growthOut.landed_cost_model.unit_manufacturing_cost}`
                        : 'Not supplied'}
                    </div>
                  </div>
                  <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                    <div className="text-[11px] text-slate-500">Wholesale Spread</div>
                    <div className="font-bold text-slate-900">
                      {growthOut.landed_cost_model.domestic_wholesale_spread != null
                        ? `${growthOut.landed_cost_model.source_currency} ${growthOut.landed_cost_model.domestic_wholesale_spread} (${growthOut.landed_cost_model.domestic_wholesale_margin_pct}%)`
                        : 'Unavailable'}
                    </div>
                  </div>
                  <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                    <div className="text-[11px] text-slate-500">Ex-Factory Retail Spread</div>
                    <div className="font-bold text-slate-900">
                      {growthOut.landed_cost_model.domestic_retail_spread != null
                        ? `${growthOut.landed_cost_model.source_currency} ${growthOut.landed_cost_model.domestic_retail_spread} (${growthOut.landed_cost_model.domestic_retail_gross_margin_pct}%)`
                        : 'Unavailable'}
                    </div>
                  </div>
                  <div className="rounded-lg border border-amber-200 bg-amber-50 p-3">
                    <div className="text-[11px] text-amber-800">Export Net Margin Verified</div>
                    <div className="font-bold text-amber-950">
                      {growthOut.landed_cost_model.export_net_margin_verified ? 'Yes' : `No (${growthOut.landed_cost_model.unverified_cost_count} cost quotes needed)`}
                    </div>
                  </div>
                </div>
                <FinancialEconomicsChart landedCost={growthOut.landed_cost_model} />
                <p className="text-slate-600">{growthOut.landed_cost_model.interpretation_note}</p>
              </div>
            </Card>
          )}

          {/* Product Modification Groups */}
          <Card
            title={
              <SectionTitleWithInfo
                title="Recommended Product & Go-To-Market Modifications"
                infoKey="productModification"
              />
            }
            subtitle="Organized by functional area—distinguishing essential changes, optional experiments, and verification checks"
          >
            <div className="grid gap-4 md:grid-cols-2">
              {/* 1. Product Adaptation / Cultural Context */}
              <div className="rounded-xl border border-slate-200 bg-white p-4 text-xs space-y-2">
                <div className="flex items-center justify-between">
                  <h4 className="font-bold text-slate-900">
                    Product Adaptation &amp; Cultural Fit
                    {domainLabel ? ` (${domainLabel})` : ''}
                  </h4>
                  <StatusBadge
                    value={growthOut.no_modification_justified ? 'Keep Core Product' : 'Reviewed'}
                  />
                </div>
                <p className="text-slate-600">
                  {growthOut.no_modification_justified
                    ? 'No product modification is currently justified by the available evidence.'
                    : creativeOut.cultural_adaptation_summary ||
                      (Array.isArray(creativeOut.recommended_creative_changes) &&
                        creativeOut.recommended_creative_changes[0]) ||
                      `Keep verified product attributes aligned with regional expectations in ${targetLocationName}.`}
                </p>
                {(Array.isArray(creativeOut.product_modifications) && creativeOut.product_modifications.length > 0
                  ? creativeOut.product_modifications
                  : Array.isArray(culturalOut.cultural_barriers)
                    ? culturalOut.cultural_barriers.map((b) => ({
                        suggestion: b.finding,
                        rationale: b.explanation !== b.finding ? b.explanation : null,
                      }))
                    : []
                )
                  .slice(0, 3)
                  .map((m, i) => (
                    <div key={i} className="rounded-lg bg-slate-50 p-2.5">
                      <div className="font-semibold text-slate-800">{m.suggestion || m.area || m}</div>
                      {m.rationale && <div className="mt-0.5 text-slate-600">{m.rationale}</div>}
                    </div>
                  ))}
              </div>

              {/* 2. Packaging & Language */}
              <div className="rounded-xl border border-slate-200 bg-white p-4 text-xs space-y-2">
                <div className="flex items-center justify-between">
                  <h4 className="font-bold text-slate-900">Packaging, Language &amp; Visuals</h4>
                  <StatusBadge value={visualOut.target_language || creativeOut.target_language || 'Local'} />
                </div>
                {Array.isArray(visualOut.visual_recommendations) &&
                  visualOut.visual_recommendations.slice(0, 3).map((v, i) => {
                    const label = (v.aspect || 'Packaging')
                      .replace(/_/g, ' ')
                      .replace(/\b\w/g, (ch) => ch.toUpperCase())
                    const change =
                      v.recommendation || v.proposed_visual_change || v.suggested_change || 'Review packaging alignment'
                    const why = v.rationale || v.reason_for_change
                    return (
                      <div key={i} className="rounded-lg bg-slate-50 p-2.5">
                        <div className="font-semibold text-slate-800">
                          {label}: {change}
                        </div>
                        {why && <div className="mt-0.5 text-slate-600">{why}</div>}
                      </div>
                    )
                  })}
              </div>

              {/* 3. Pricing & Distribution */}
              <div className="rounded-xl border border-slate-200 bg-white p-4 text-xs space-y-2">
                <h4 className="font-bold text-slate-900">Pricing &amp; Distribution Fit</h4>
                {(() => {
                  const channels =
                    Array.isArray(growthOut.channel_recommendations) && growthOut.channel_recommendations.length > 0
                      ? growthOut.channel_recommendations
                      : distChannels.map((d) => ({
                          channel_name: (d.channel || 'Channel').replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase()),
                          suitability_rating: translateTechnicalLabel(d.suitability, 'Under Review'),
                          pricing_note: d.what_to_do || d.reason,
                        }))
                  return channels.length > 0 ? (
                    channels.slice(0, 3).map((ch, i) => (
                      <div key={i} className="rounded-lg bg-slate-50 p-2.5">
                        <div className="font-semibold text-slate-800">
                          {ch.channel_name} ({ch.suitability_rating})
                        </div>
                        {ch.pricing_note && <div className="mt-0.5 text-slate-600">{ch.pricing_note}</div>}
                      </div>
                    ))
                  ) : (
                    <p className="text-slate-500">Supply base price and unit cost to refine channel margins.</p>
                  )
                })()}
              </div>

              {/* 4. Marketing & Compliance Verification */}
              <div className="rounded-xl border border-slate-200 bg-white p-4 text-xs space-y-2">
                <div className="flex items-center justify-between">
                  <h4 className="font-bold text-[#07372F]">Marketing &amp; Compliance Checks</h4>
                  <ShieldCheck className="size-4 text-[#087A5B]" />
                </div>
                {(Array.isArray(growthOut.marketing_recommendations) && growthOut.marketing_recommendations.length > 0
                  ? growthOut.marketing_recommendations
                  : Array.isArray(growthOut.marketing_strategy)
                    ? growthOut.marketing_strategy.map((m) => m.description || m.reason).filter(Boolean)
                    : []
                )
                  .slice(0, 2)
                  .map((m, i) => (
                    <div key={i} className="rounded-lg bg-[#E8F5EF]/60 p-2 text-[#172923]">
                      <span className="font-semibold">Positioning:</span> {m}
                    </div>
                  ))}
                {Array.isArray(complianceOut.corrective_actions) &&
                  complianceOut.corrective_actions.slice(0, 3).map((c, i) => (
                    <div key={i} className="flex items-start gap-1.5 rounded-lg bg-amber-50 p-2 text-amber-900">
                      <AlertTriangle className="mt-0.5 size-3.5 shrink-0" />
                      <span>{c}</span>
                    </div>
                  ))}
              </div>
            </div>

            {(() => {
              const analogs =
                Array.isArray(analogOut.analog_cases) && analogOut.analog_cases.length > 0
                  ? analogOut.analog_cases
                  : Array.isArray(analogOut.recommended_analogs)
                    ? analogOut.recommended_analogs.map((a) => ({
                        analog_product: a.case_name,
                        lesson_learned: Array.isArray(a.transferable_lessons) ? a.transferable_lessons[0] : a.rationale,
                      }))
                    : []
              return (
                analogs.length > 0 && (
                  <div className="mt-4 rounded-xl border border-slate-200 bg-slate-50/70 p-4 text-xs space-y-1.5">
                    <div className="font-bold text-slate-900">Comparable Regional Analog Insights</div>
                    {analogs.slice(0, 2).map((ac, idx) => (
                      <div key={idx} className="text-slate-600">
                        <span className="font-semibold text-slate-800">{ac.analog_product || ac.title}:</span>{' '}
                        {ac.lesson_learned || ac.summary || ac.relevance_reason}
                      </div>
                    ))}
                  </div>
                )
              )
            })()}

            {/* Action Plan */}
            {Array.isArray(growthOut.launch_sequence) && growthOut.launch_sequence.length > 0 && (
              <div className="mt-5 rounded-xl border border-emerald-200 bg-emerald-50/50 p-4 text-xs">
                <div className="flex items-center gap-1.5 font-bold text-emerald-900">
                  <CheckCircle2 className="size-4" />
                  Pre-Launch Action Plan
                </div>
                <ol className="mt-2 list-decimal pl-5 space-y-1 text-emerald-900">
                  {growthOut.launch_sequence.map((step, i) => (
                    <li key={i}>{step}</li>
                  ))}
                </ol>
              </div>
            )}
          </Card>
        </div>
      )}

      {/* Business-Friendly Decision Sections (Available across both Strategy A and Strategy B) */}
      {hasBusinessDecisionsSection && (
        <div className="space-y-6" data-testid="business-decision-sections">
          {/* Action-Grouped Product & Market Decisions */}
          <Card
            title="Actionable Decisions: What to Change, Keep, or Avoid"
            subtitle="Separates validated changes, optional tests requiring validation, traits to keep unchanged, and unsuitable paths"
          >
            {growthOut.no_modification_justified && (
              <div className="mb-4 flex items-start gap-2.5 rounded-xl border border-[#B7DFCE] bg-[#E8F5EF] p-3.5 text-xs text-[#064B3C]">
                <CheckCircle2 className="mt-0.5 size-4 shrink-0 text-[#087A5B]" />
                <div>
                  <span className="font-bold">Core Product Assessment:</span>{' '}
                  No product modification is currently justified by the available evidence. Keep your core offering intact and focus on channel fit and local launch execution.
                </div>
              </div>
            )}

            <div className="grid gap-4 lg:grid-cols-2">
              {/* Recommended Changes */}
              <div className="rounded-xl border border-emerald-200 bg-emerald-50/40 p-4 text-xs space-y-2.5">
                <div className="flex items-center justify-between gap-2">
                  <h4 className="font-bold text-emerald-950">Recommended Changes</h4>
                  <span className="rounded-full bg-emerald-100 px-2 py-0.5 text-[11px] font-semibold text-emerald-800">
                    {changeRecommendedItems.length}
                  </span>
                </div>
                {changeRecommendedItems.length === 0 ? (
                  <p className="text-slate-600">
                    No mandatory product or strategy changes are triggered by current evidence.
                  </p>
                ) : (
                  changeRecommendedItems.slice(0, 4).map((item, idx) => (
                    <div key={idx} className="rounded-lg border border-emerald-100 bg-white p-3 space-y-1">
                      <div className="font-semibold text-slate-900">{item.title || item.what_to_do}</div>
                      <p className="text-slate-700">{item.what_to_do || item.description}</p>
                      {item.why_recommended && (
                        <p className="text-[11px] text-slate-500">
                          <span className="font-semibold">Why:</span> {item.why_recommended}
                        </p>
                      )}
                      {Array.isArray(item.implementation_guidance) && item.implementation_guidance.length > 0 && (
                        <ul className="list-disc pl-4 text-[11px] text-slate-600">
                          {item.implementation_guidance.slice(0, 2).map((step, sIdx) => (
                            <li key={sIdx}>{step}</li>
                          ))}
                        </ul>
                      )}
                    </div>
                  ))
                )}
              </div>

              {/* Keep As It Is */}
              <div className="rounded-xl border border-[#DCE8E1] bg-[#F5FAF7] p-4 text-xs space-y-2.5">
                <div className="flex items-center justify-between gap-2">
                  <h4 className="font-bold text-[#07372F]">Keep As It Is</h4>
                  <span className="rounded-full bg-[#E8F5EF] px-2 py-0.5 text-[11px] font-semibold text-[#064B3C]">
                    {keepUnchangedList.length || keepAsIsRecItems.length}
                  </span>
                </div>
                {keepUnchangedList.length === 0 && keepAsIsRecItems.length === 0 ? (
                  <p className="text-slate-600">
                    Confirm product materials and baseline pricing so validated strengths can be preserved.
                  </p>
                ) : (
                  <ul className="space-y-1.5 text-slate-700">
                    {keepUnchangedList.slice(0, 5).map((note, idx) => (
                      <li key={idx} className="flex items-start gap-1.5 rounded-lg border border-[#DCE8E1] bg-white p-2.5">
                        <CheckCircle2 className="mt-0.5 size-3.5 shrink-0 text-[#087A5B]" />
                        <span>{note}</span>
                      </li>
                    ))}
                    {keepUnchangedList.length === 0 &&
                      keepAsIsRecItems.slice(0, 3).map((item, idx) => (
                        <li key={idx} className="rounded-lg border border-[#DCE8E1] bg-white p-2.5">
                          <span className="font-semibold">{item.title}:</span> {item.what_to_do}
                        </li>
                      ))}
                  </ul>
                )}
              </div>

              {/* Optional Improvements / Further Validation Required */}
              <div className="rounded-xl border border-amber-200 bg-amber-50/40 p-4 text-xs space-y-2.5">
                <div className="flex items-center justify-between gap-2">
                  <h4 className="font-bold text-amber-950">Optional / Needs Further Validation</h4>
                  <span className="rounded-full bg-amber-100 px-2 py-0.5 text-[11px] font-semibold text-amber-800">
                    {optionalValidationItems.length}
                  </span>
                </div>
                {optionalValidationItems.length === 0 ? (
                  <p className="text-slate-600">No optional experiments pending.</p>
                ) : (
                  optionalValidationItems.slice(0, 4).map((item, idx) => (
                    <div key={idx} className="rounded-lg border border-amber-100 bg-white p-3 space-y-1">
                      <div className="font-semibold text-slate-900">{item.title || item.what_to_do}</div>
                      <p className="text-slate-700">{item.what_to_do || item.description}</p>
                      {item.validation_needed && (
                        <p className="text-[11px] text-amber-800">
                          <span className="font-semibold">Check next:</span> {item.validation_needed}
                        </p>
                      )}
                    </div>
                  ))
                )}
              </div>

              {/* Not Recommended */}
              <div className="rounded-xl border border-rose-200 bg-rose-50/40 p-4 text-xs space-y-2.5">
                <div className="flex items-center justify-between gap-2">
                  <h4 className="font-bold text-rose-950">Not Recommended for This Product</h4>
                  <span className="rounded-full bg-rose-100 px-2 py-0.5 text-[11px] font-semibold text-rose-800">
                    {notRecommendedItems.length}
                  </span>
                </div>
                {notRecommendedItems.length === 0 ? (
                  <p className="text-slate-600">No unsuitable channels or rejected options flagged.</p>
                ) : (
                  notRecommendedItems.slice(0, 4).map((item, idx) => (
                    <div key={idx} className="rounded-lg border border-rose-100 bg-white p-3 space-y-1">
                      <div className="font-semibold text-rose-900">{item.title}</div>
                      <p className="text-slate-700">{item.what_to_do || item.why_recommended}</p>
                      {item.why_recommended && item.what_to_do !== item.why_recommended && (
                        <p className="text-[11px] text-rose-700">{item.why_recommended}</p>
                      )}
                    </div>
                  ))
                )}
              </div>
            </div>

            {Array.isArray(growthOut.cross_agent_conflicts) && growthOut.cross_agent_conflicts.length > 0 && (
              <div className="mt-4 rounded-xl border border-amber-200 bg-amber-50 p-3.5 text-xs text-amber-950 space-y-1">
                <div className="font-bold">Resolved Conflicts Across Analysis Stages</div>
                {growthOut.cross_agent_conflicts.map((conflict, idx) => (
                  <p key={idx}>• {conflict}</p>
                ))}
              </div>
            )}
          </Card>

          {/* Sales & Distribution Channels (12-Field Decision Cards) */}
          {distChannels.length > 0 && (
            <Card
              title="Sales &amp; Distribution Strategy"
              subtitle="Practical channel fit, concrete implementation steps, and key tradeoffs tailored to your product"
            >
              <div className="grid gap-4 lg:grid-cols-2">
                {distChannels.map((ch, idx) => {
                  const suit = ch.suitability || 'CONDITIONAL'
                  const suitLabel = translateTechnicalLabel(suit, 'Needs Review')
                  const badgeTone =
                    suit === 'RECOMMENDED'
                      ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
                      : suit === 'NOT_RECOMMENDED'
                        ? 'border-rose-200 bg-rose-50 text-rose-800'
                        : 'border-amber-200 bg-amber-50 text-amber-800'
                  return (
                    <article
                      key={ch.channel || idx}
                      className="rounded-xl border border-[#DCE8E1] bg-white p-4 text-xs space-y-2.5"
                    >
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <div>
                          <div className="text-sm font-bold text-[#07372F]">
                            {ch.title || (ch.channel || 'Channel').replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())}
                          </div>
                          <div className="mt-0.5 text-[11px] text-[#64756D]">
                            Confidence: {translateTechnicalLabel(ch.confidence, 'Needs validation')}
                            {ch.priority ? ` · Priority: ${translateTechnicalLabel(ch.priority, ch.priority)}` : ''}
                          </div>
                        </div>
                        <span className={`rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${badgeTone}`}>
                          {suitLabel}
                        </span>
                      </div>

                      {ch.what_to_do && (
                        <p className="rounded-lg bg-[#F5FAF7] p-2.5 text-[#172923]">
                          <span className="font-semibold">What to do:</span> {ch.what_to_do}
                        </p>
                      )}
                      {(ch.why_recommended || ch.reason) && (
                        <p className="text-slate-700">
                          <span className="font-semibold">Why suitable:</span> {ch.why_recommended || ch.reason}
                        </p>
                      )}
                      {ch.product_relevance && (
                        <p className="text-slate-600">
                          <span className="font-semibold">Product fit:</span> {ch.product_relevance}
                        </p>
                      )}
                      {Array.isArray(ch.implementation_guidance) && ch.implementation_guidance.length > 0 && (
                        <div>
                          <div className="font-semibold text-slate-800">How to implement</div>
                          <ol className="mt-1 list-decimal pl-4 space-y-0.5 text-slate-600">
                            {ch.implementation_guidance.slice(0, 3).map((step, sIdx) => (
                              <li key={sIdx}>{step}</li>
                            ))}
                          </ol>
                        </div>
                      )}
                      {(ch.risks_and_tradeoffs?.length > 0 || ch.risks?.length > 0) && (
                        <p className="text-rose-800">
                          <span className="font-semibold">Tradeoffs &amp; risks:</span>{' '}
                          {(ch.risks_and_tradeoffs?.length ? ch.risks_and_tradeoffs : ch.risks).slice(0, 2).join(' ')}
                        </p>
                      )}
                      {ch.validation_needed && (
                        <p className="text-[11px] text-[#64756D]">
                          <span className="font-semibold">Validation check:</span> {ch.validation_needed}
                        </p>
                      )}
                    </article>
                  )
                })}
              </div>
            </Card>
          )}

          {/* Sources & Real-World Evidence */}
          {allExternalSources.length > 0 && (
            <Card
              title="Sources &amp; Real-World Market Evidence"
              subtitle="Live external articles and official references retrieved during analysis"
            >
              <div className="grid gap-2.5 sm:grid-cols-2">
                {allExternalSources.slice(0, 8).map((src, idx) => (
                  <a
                    key={src.url || idx}
                    href={src.url}
                    target="_blank"
                    rel="noreferrer"
                    className="block rounded-lg border border-[#DCE8E1] bg-[#F8FBF9] p-3 text-xs hover:border-[#087A5B]"
                  >
                    <div className="font-semibold text-[#064B3C] line-clamp-1">{src.title}</div>
                    <div className="mt-1 text-[11px] text-[#64756D]">
                      {src.publisher || 'Web source'} ·{' '}
                      {translateTechnicalLabel(src.qualityLabel, 'External source')} ·{' '}
                      {translateTechnicalLabel(src.freshness, 'Date not specified')}
                    </div>
                  </a>
                ))}
              </div>
            </Card>
          )}
        </div>
      )}

      {/* Interactive Geographic Map Verification */}
      <Card
        title="Geographic Intelligence & Verified Coordinates"
        subtitle="3D Global Globe alongside detailed interactive coordinates plotted strictly from verified evidence"
      >
        <div className="space-y-4">
          {mapMarkers.length > 0 && (
            <GlobalMarketAtlas
              markers={mapMarkers}
              title="3D Global Market Overview"
              subtitle="Rotate and click verified destination pins; detailed street/region map remains directly below."
              heightClass="h-[260px]"
            />
          )}
          {import.meta.env.VITE_MAPBOX_ACCESS_TOKEN ? (
            <GeoIntelligenceMap markers={mapMarkers} />
          ) : mapMarkers.length === 0 ? (
            <div
              data-testid="map-no-coordinates"
              className="flex h-64 flex-col items-center justify-center gap-2 rounded-xl border border-dashed border-slate-300 bg-slate-50 p-6 text-center"
            >
              <Compass className="size-7 text-slate-400" aria-hidden="true" />
              <h3 className="text-sm font-semibold text-slate-900">
                Verified Geographic Coordinates Unavailable
              </h3>
              <p className="max-w-md text-xs leading-relaxed text-slate-500">
                No verified latitude/longitude coordinates were returned for this analysis. Prodapt
                does not fabricate map coordinates or GIS metrics.
              </p>
            </div>
          ) : (
            <LocationMap
              locations={osmLocations}
              interactive={false}
              testId="strategy-results-osm-map"
            />
          )}
        </div>
      </Card>

      {/* Expandable Technical Details (keeps novice view simple while preserving full transparency) */}
      <div className="min-w-0 rounded-xl border border-slate-200 bg-white">
        <button
          type="button"
          onClick={() => setShowTechnicalAgents((prev) => !prev)}
          aria-expanded={showTechnicalAgents}
          className="flex w-full items-center justify-between gap-2 px-4 py-3.5 text-left text-xs font-semibold text-slate-700 hover:bg-slate-50 sm:px-5"
        >
          <span className="inline-flex min-w-0 items-center gap-2">
            <Sparkles className="size-4 shrink-0 text-[#087A5B]" />
            <span className="break-words">
              Detailed Reasoning, Analog Cases &amp; Citations ({resultsData?.agents?.length || 0} stages)
            </span>
          </span>
          {showTechnicalAgents ? <ChevronUp className="size-4 shrink-0" /> : <ChevronDown className="size-4 shrink-0" />}
        </button>
        {showTechnicalAgents && (
          <div className="min-w-0 grid gap-4 border-t border-slate-100 p-4 sm:p-5 lg:grid-cols-2">
            {(resultsData?.agents || []).map((row) => (
              <AgentResultCard key={row.agent_name} record={row} />
            ))}
          </div>
        )}
      </div>
    </div>
  )
}

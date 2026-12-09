import { AlertTriangle, BookOpen, CheckCircle2, ExternalLink, Info, ShieldAlert } from 'lucide-react'
import { AGENT_MAP } from '../../constants/agents'
import { formatScore, formatTimestamp, translateTechnicalLabel } from '../../utils/formatters'
import { InfoPopover, METRIC_INFO_COPY } from '../common/InfoPopover'
import { StatusBadge } from '../common/StatusBadge'

function StringList({ title, items, tone = 'slate' }) {
  if (!Array.isArray(items) || items.length === 0) return null
  const toneClass =
    tone === 'amber'
      ? 'bg-amber-50/70 border-amber-200 text-amber-900'
      : tone === 'rose'
        ? 'bg-rose-50/70 border-rose-200 text-rose-900'
        : 'bg-slate-50 border-slate-200 text-slate-800'

  return (
    <div className={`rounded-lg border p-3 ${toneClass}`}>
      <div className="mb-1.5 text-xs font-semibold uppercase tracking-wide opacity-80">
        {title}
      </div>
      <ul className="list-disc space-y-1 pl-4 text-xs leading-relaxed break-words">
        {items.slice(0, 6).map((item, idx) => (
          <li key={`${title}-${idx}`} className="break-words">
            {typeof item === 'string' ? item : item?.description || item?.name || JSON.stringify(item)}
          </li>
        ))}
      </ul>
    </div>
  )
}

function AgentSpecificBody({ agentName, data }) {
  if (!data || typeof data !== 'object') return null

  switch (agentName) {
    case 'product_profiler': {
      const profile = data.product_profile || {}
      const readiness = data.expansion_readiness || {}
      return (
        <div className="space-y-3">
          <div className="grid gap-3 sm:grid-cols-3">
            <div className="rounded-lg bg-slate-50 p-3">
              <div className="text-[11px] font-medium text-slate-500">Product</div>
              <div className="mt-0.5 text-sm font-semibold text-slate-900">
                {profile.name || 'Unavailable'}
              </div>
              <div className="text-xs text-slate-500">
                {profile.product_type || '—'} · {profile.category || 'Uncategorized'}
              </div>
            </div>
            <div className="rounded-lg bg-slate-50 p-3">
              <div className="text-[11px] font-medium text-slate-500">Readiness</div>
              <div className="mt-1">
                <StatusBadge value={readiness.status || 'UNKNOWN'} />
              </div>
            </div>
            <div className="rounded-lg bg-slate-50 p-3">
              <div className="text-[11px] font-medium text-slate-500">Ready for Locations</div>
              <div className="mt-0.5 text-sm font-semibold text-slate-900">
                {readiness.ready_for_location_analysis ? 'Yes' : 'No'}
              </div>
            </div>
          </div>
          <StringList title="Expansion Opportunities" items={data.expansion_opportunities} />
          <StringList title="Missing Information" items={data.missing_information} tone="amber" />
        </div>
      )
    }

    case 'location_recommender': {
      const recs = Array.isArray(data.recommendations) ? data.recommendations : []
      return (
        <div className="space-y-3">
          {data.insufficient_evidence && (
            <div className="flex items-center gap-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900">
              <AlertTriangle className="size-4 shrink-0 text-amber-600" />
              <span>Insufficient evidence in Knowledge Base for full location ranking.</span>
            </div>
          )}
          {recs.length > 0 ? (
            <div className="grid gap-2 sm:grid-cols-3">
              {recs.map((rec) => (
                <div
                  key={`${rec.location}-${rec.rank}`}
                  className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-slate-900">
                      #{rec.rank} {rec.location}
                    </span>
                    <StatusBadge value={rec.confidence} />
                  </div>
                  <div className="mt-1 text-slate-600">
                    Score: <span className="font-semibold">{formatScore(rec.overall_suitability_score)}</span> · Coverage:{' '}
                    <span className="font-semibold">{formatScore(rec.evidence_coverage)}</span>
                  </div>
                  {rec.why_selected && (
                    <p className="mt-1.5 line-clamp-3 text-slate-600">{rec.why_selected}</p>
                  )}
                </div>
              ))}
            </div>
          ) : (
            <p className="text-xs text-slate-500">No ranked location recommendations returned.</p>
          )}
        </div>
      )
    }

    case 'cultural_analyst': {
      const adaptations = Array.isArray(data.recommended_adaptations) ? data.recommended_adaptations : []
      const compat = data.overall_cultural_compatibility || data.compatibility_rating || 'INSUFFICIENT_EVIDENCE'
      const loc = data.target_location || data.target_state
      return (
        <div className="space-y-3">
          <div className="flex flex-wrap items-center gap-3 text-xs">
            <span>
              Compatibility: <StatusBadge value={compat} />
            </span>
            {loc && (
              <span className="text-slate-600">Target Location: <strong>{loc}</strong></span>
            )}
          </div>
          {adaptations.length > 0 && (
            <StringList
              title="Recommended Cultural Adaptations"
              items={adaptations.map((a) => `${a.adaptation} (${a.priority}): ${a.rationale}`)}
            />
          )}
          <StringList title="Positive Cultural Factors" items={(data.positive_cultural_factors || []).map((f) => f.finding || f)} />
          <StringList title="Cultural Barriers" items={(data.cultural_barriers || []).map((b) => b.finding || b)} tone="rose" />
          <StringList title="Missing Information" items={data.missing_information} tone="amber" />
        </div>
      )
    }

    case 'geo_intelligence': {
      const identity = data.location_identity || {}
      return (
        <div className="space-y-3">
          <div className="grid gap-3 sm:grid-cols-3 text-xs">
            <div className="rounded-lg bg-slate-50 p-3">
              <div className="text-slate-500">Target Location</div>
              <div className="mt-0.5 font-semibold text-slate-900">
                {identity.display_location || identity.state || 'Unavailable'}
              </div>
            </div>
            <div className="rounded-lg bg-slate-50 p-3">
              <div className="text-slate-500">Suitability</div>
              <div className="mt-1">
                <StatusBadge value={data.suitability_status || 'INSUFFICIENT_EVIDENCE'} />
              </div>
            </div>
            <div className="rounded-lg bg-slate-50 p-3">
              <div className="text-slate-500">Geo Score / Coverage</div>
              <div className="mt-0.5 font-semibold text-slate-900">
                {formatScore(data.overall_geo_score)} / {formatScore(data.evidence_coverage)}
              </div>
            </div>
          </div>
          <StringList title="Distribution & Accessibility" items={data.distribution_and_accessibility} />
          <StringList title="Missing Data Warnings" items={data.missing_data_warnings} tone="amber" />
          <StringList title="Human Validation Required" items={data.human_validation_requirements} tone="amber" />
        </div>
      )
    }

    case 'success_analog_advisor': {
      const analogs = Array.isArray(data.recommended_analogs)
        ? data.recommended_analogs
        : Array.isArray(data.analogs)
          ? data.analogs
          : []
      const strategies = data.transferable_strategies || data.strategic_takeaways || []
      return (
        <div className="space-y-3">
          <div className="text-xs text-slate-600">
            Documented Analogs Found: <strong>{data.analogs_found ?? analogs.length}</strong>
          </div>
          {analogs.length > 0 && (
            <StringList
              title="Top Analogs"
              items={analogs.map((a) => `${a.case_name || a.case_title || a.brand_or_product || 'Analog'} (${a.documented_outcome || a.outcome || 'UNKNOWN'})`)}
            />
          )}
          <StringList title="Transferable Strategies" items={strategies} />
          <StringList title="Recommended Actions" items={data.recommended_actions} />
          <StringList title="Missing Information" items={data.missing_information} tone="amber" />
        </div>
      )
    }

    case 'creative_modifier': {
      const names = (data.localized_product_names || []).map((i) => i.localized_content || i)
      const taglines = (data.marketing_taglines || []).map((i) => i.localized_content || i)
      const changes = data.recommended_creative_changes || []
      const legacy = (data.suggestions || []).map((s) => `${s.element || s.category || 'Suggestion'}: ${s.recommendation || s.adapted_copy || ''}`)
      const items = [...names, ...taglines, ...changes, ...legacy]
      const flags = data.unsupported_claims_detected || data.unsupported_claim_flags || []
      return (
        <div className="space-y-3">
          <StringList title="Localized Copy & Creative Changes" items={items} />
          <StringList
            title="Unsupported Claim Flags"
            items={flags.map((f) => `${f.claim_text || f.claim || ''}: ${f.reason || ''}`.trim())}
            tone="rose"
          />
          <StringList title="Missing Information" items={data.missing_information} tone="amber" />
        </div>
      )
    }

    case 'visual_adaptation': {
      const recs = Array.isArray(data.visual_recommendations)
        ? data.visual_recommendations
        : Array.isArray(data.recommendations)
          ? data.recommendations
          : []
      return (
        <div className="space-y-3">
          <div className="text-xs text-slate-600">
            Mode: <StatusBadge value={data.visual_mode || data.adaptation_mode || 'DESIGN_RECOMMENDATION_ONLY'} />
          </div>
          <StringList
            title="Visual Adaptation Recommendations"
            items={recs.map((r) => `${r.aspect || r.element || r.area || 'Visual'}: ${r.proposed_visual_change || r.recommendation || r.rationale || ''}`)}
          />
          <StringList title="Missing Upstream Information" items={data.missing_upstream_information} tone="amber" />
        </div>
      )
    }

    case 'compliance_validator': {
      const combinedReqs = [
        ...(data.non_compliant_items || []),
        ...(data.partially_compliant_items || []),
        ...(data.human_review_items || []),
        ...(data.missing_information_items || []),
        ...(data.compliant_items || []),
      ]
      const reqs = combinedReqs.length > 0 ? combinedReqs : (Array.isArray(data.requirements) ? data.requirements : [])
      return (
        <div className="space-y-3">
          <div className="flex flex-wrap items-center gap-3 text-xs">
            <span>Overall Compliance: <StatusBadge value={data.overall_compliance_status || data.overall_status || 'INSUFFICIENT_EVIDENCE'} /></span>
            {data.requirements_evaluated != null && (
              <span className="text-slate-600">Checks Evaluated: <strong>{data.requirements_evaluated}</strong></span>
            )}
          </div>
          <StringList
            title="Compliance Checks"
            items={reqs.map((r) => `${r.requirement_name || r.requirement || r.title || 'Check'} — ${r.compliance_status || r.status || 'UNKNOWN'} (${r.severity || 'INFO'})`)}
          />
          <StringList title="Corrective Actions" items={data.corrective_actions} tone="amber" />
        </div>
      )
    }

    case 'risk_simulator': {
      const overall = data.overall_risk_assessment || {}
      const risks = Array.isArray(data.risks)
        ? data.risks
        : Array.isArray(data.risk_items)
          ? data.risk_items
          : []
      return (
        <div className="space-y-3">
          <div className="flex flex-wrap items-center gap-3 text-xs">
            <span>Overall Risk: <StatusBadge value={overall.overall_risk_level || overall.overall_severity || overall.risk_level || 'MODERATE'} /></span>
            <span className="text-slate-600">Identified Risks: <strong>{overall.total_risks_identified ?? risks.length}</strong></span>
          </div>
          <StringList
            title="Top Risk Items"
            items={risks.map((r) => `[${r.overall_severity || r.severity || 'MEDIUM'}] ${r.title || r.risk_description || ''}`)}
            tone="rose"
          />
          <StringList title="Mitigation Recommendations" items={data.mitigation_recommendations} />
        </div>
      )
    }

    case 'business_growth_optimizer': {
      const strategy = Array.isArray(data.market_entry_strategy)
        ? data.market_entry_strategy
        : Array.isArray(data.strategic_recommendations)
          ? data.strategic_recommendations
          : []
      const actions = data.short_term_actions || []
      const pricing = (data.pricing_recommendations || []).map((p) =>
        p.recommended_price != null
          ? `${p.channel}: ${p.currency} ${p.recommended_price} (${p.comparable_count} comparable)`
          : `${p.channel}: Price omitted (no verified comparable)`,
      )
      return (
        <div className="space-y-3">
          <div className="flex flex-wrap items-center gap-3 text-xs">
            <span>Launch Readiness: <StatusBadge value={data.launch_readiness || 'CONDITIONAL_ON_COMPLIANCE'} /></span>
          </div>
          {data.overall_business_assessment && (
            <p className="text-xs leading-relaxed text-slate-700">{data.overall_business_assessment}</p>
          )}
          <StringList
            title="Market Entry & Action Priorities"
            items={[...strategy, ...actions].map(
              (r) => `[${translateTechnicalLabel(r.priority, 'Medium')}] ${r.title || r.what_to_do || r.description || r.recommendation || ''}`,
            )}
          />
          <StringList title="Keep Unchanged" items={data.keep_unchanged} />
          <StringList title="Channel Pricing Evidence" items={pricing} />
          <StringList title="Missing Financial / Evidence Data" items={data.missing_information} tone="amber" />
        </div>
      )
    }

    default:
      return null
  }
}

export function AgentResultCard({ record }) {
  const spec = AGENT_MAP[record.agent_name] || {
    label: record.agent_name,
    description: '',
  }
  const outputData = record.output_data || null
  const warnings = Array.isArray(outputData?.warnings) ? outputData.warnings : []
  const citations = Array.isArray(outputData?.citations) ? outputData.citations : []
  const extNotes = outputData?.external_research_notes || null
  const extSources = Array.isArray(extNotes?.sources) ? extNotes.sources : []
  const provenance =
    outputData?.execution_provenance || outputData?.execution?.execution_provenance || null
  const rawExecMode = provenance?.execution_mode || outputData?.execution?.execution_mode || null
  const execBadgeValue = provenance?.final_execution_mode || rawExecMode
  const actualProvider = provenance?.actual_provider_used || provenance?.llm_provider || null
  const actualModel = provenance?.actual_model || provenance?.llm_model || null
  const humanReview =
    outputData?.human_validation_requirements ||
    outputData?.human_review_requirements ||
    []

  const isSkipped = record.status === 'SKIPPED' || Boolean(record.is_skipped)
  const isFailed = !isSkipped && record.status === 'FAILED'

  const fallbackActive = Boolean(
    provenance?.fallback_used ||
      rawExecMode === 'DETERMINISTIC_FALLBACK' ||
      rawExecMode === 'LLM_WITH_DETERMINISTIC_FALLBACK',
  )
  const hasConflict = Boolean(
    extNotes?.contradiction_detected || outputData?.evidence?.assessment?.contradiction_detected,
  )
  const hasStaleSources = Number(extNotes?.stale_source_count || 0) > 0
  const searchOnlyExternal =
    extSources.length > 0 &&
    extSources.every((s) => (s.verification_state || 'SEARCH_RESULT_ONLY') === 'SEARCH_RESULT_ONLY')
  const complianceNeedsReview =
    record.agent_name === 'compliance_validator' &&
    outputData?.overall_compliance_status === 'REQUIRES_HUMAN_REVIEW'

  const reliabilityAlerts = []
  if (fallbackActive && !isSkipped && !isFailed) {
    reliabilityAlerts.push(
      'AI synthesis fell back to deterministic rules for part or all of this step; conclusions reflect structured data rules.',
    )
  }
  if (complianceNeedsReview) {
    reliabilityAlerts.push(
      'Compliance requires human legal verification: official regulatory backing could not be independently established.',
    )
  }
  if (hasConflict) {
    reliabilityAlerts.push('Conflicting evidence detected across retrieved sources; inspect cited details below.')
  }
  if (hasStaleSources) {
    reliabilityAlerts.push('One or more external sources may be outdated for fast-changing market facts.')
  }
  if (searchOnlyExternal) {
    reliabilityAlerts.push('External evidence reflects search-result snippets only; open source links to confirm full context.')
  }

  return (
    <article className="min-w-0 rounded-xl border border-slate-200 bg-white p-4 shadow-xs sm:p-5 break-words">
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-100 pb-3">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="text-sm font-semibold text-slate-900">{spec.label}</h3>
            <StatusBadge value={isSkipped ? 'SKIPPED' : record.status} />
            {(record.confidence || outputData?.confidence) && (
              <StatusBadge value={record.confidence || outputData?.confidence} />
            )}
            {execBadgeValue && (
              <span className="inline-flex items-center gap-1">
                <StatusBadge value={execBadgeValue} />
                {METRIC_INFO_COPY.executionMode && (
                  <InfoPopover {...METRIC_INFO_COPY.executionMode} label="Execution mode" />
                )}
              </span>
            )}
          </div>
          {spec.description && (
            <p className="mt-1 text-xs text-slate-500">{spec.description}</p>
          )}
          {(actualProvider || provenance?.primary_provider || provenance?.response_status) && (
            <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-0.5 text-[11px] text-slate-500">
              {provenance?.primary_provider && (
                <span>Primary: {provenance.primary_provider}</span>
              )}
              {actualProvider && provenance?.llm_succeeded && (
                <span>
                  Used: {actualProvider}
                  {actualModel ? ` (${actualModel})` : ''}
                </span>
              )}
              {Number(provenance?.attempt_count || 0) > 0 && (
                <span>Attempts: {provenance.attempt_count}</span>
              )}
              {(provenance?.total_token_usage || provenance?.request_token_estimate) && (
                <span>
                  Tokens: {provenance.total_token_usage || `~${provenance.request_token_estimate} est`}
                </span>
              )}
              {provenance?.response_status && (
                <span>Status: {provenance.response_status}</span>
              )}
              {provenance?.validation_status && (
                <span>Validation: {provenance.validation_status}</span>
              )}
              {provenance?.recommendation_reliability && (
                <span>Reliability: {provenance.recommendation_reliability}</span>
              )}
              {provenance?.retry_reason && (
                <span className="text-amber-700">Retry: {provenance.retry_reason}</span>
              )}
              {provenance?.fallback_reason && (
                <span className="text-amber-700">Fallback: {provenance.fallback_reason}</span>
              )}
            </div>
          )}
        </div>
        <div className="text-[11px] text-slate-400">
          {formatTimestamp(record.created_at)}
        </div>
      </div>

      <div className="mt-4 space-y-3">
        {isSkipped && (
          <div className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2.5 text-xs text-amber-900">
            <AlertTriangle className="mt-0.5 size-4 shrink-0 text-amber-600" aria-hidden="true" />
            <div>
              <div className="font-semibold">Agent Skipped</div>
              <div className="mt-0.5">{record.rationale || record.error_message || 'Skipped because mandatory upstream stage failed.'}</div>
            </div>
          </div>
        )}

        {isFailed && (
          <div
            role="alert"
            className="flex items-start gap-2 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2.5 text-xs text-rose-800"
          >
            <ShieldAlert className="mt-0.5 size-4 shrink-0 text-rose-600" aria-hidden="true" />
            <div>
              <div className="font-semibold">Agent Execution Failed</div>
              <div className="mt-0.5">{record.error_message || 'No error detail returned.'}</div>
            </div>
          </div>
        )}

        {!isSkipped && !isFailed && !record.has_data && (
          <div className="flex items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2.5 text-xs text-slate-600">
            <Info className="size-4 shrink-0 text-slate-400" aria-hidden="true" />
            <span>No structured payload was persisted for this execution.</span>
          </div>
        )}

        {!isSkipped && !isFailed && reliabilityAlerts.length > 0 && (
          <div className="rounded-lg border border-amber-200 bg-amber-50/90 px-3 py-2.5 text-xs text-amber-950 space-y-1">
            <div className="flex items-center gap-1.5 font-semibold text-amber-900">
              <AlertTriangle className="size-3.5 shrink-0 text-amber-600" aria-hidden="true" />
              <span>Evidence &amp; Reliability Notice</span>
            </div>
            <ul className="list-disc pl-4 space-y-0.5">
              {reliabilityAlerts.map((msg, i) => (
                <li key={i}>{msg}</li>
              ))}
            </ul>
          </div>
        )}

        {!isSkipped && record.rationale && (
          <p className="text-xs leading-relaxed text-slate-700">{record.rationale}</p>
        )}

        {outputData && <AgentSpecificBody agentName={record.agent_name} data={outputData} />}

        {provenance && (
          <div className="rounded-lg border border-slate-200 bg-slate-50/80 p-3 text-xs">
            <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
              <span className="inline-flex items-center gap-1.5 font-semibold text-slate-700">
                Evidence Quality Summary
                {METRIC_INFO_COPY.sourceQuality && (
                  <InfoPopover {...METRIC_INFO_COPY.sourceQuality} label="Source quality" />
                )}
              </span>
              {extNotes?.retrieved_at && (
                <span className="text-[11px] text-slate-500">
                  Last retrieved: {formatTimestamp(extNotes.retrieved_at)}
                </span>
              )}
            </div>
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-5">
              <div className="rounded bg-white px-2.5 py-1.5 border border-slate-200">
                <div className="text-[10px] text-slate-500">Sources</div>
                <div className="font-semibold text-slate-900">{provenance.source_count ?? 0}</div>
              </div>
              <div className="rounded bg-white px-2.5 py-1.5 border border-emerald-200">
                <div className="text-[10px] text-emerald-700">High Quality</div>
                <div className="font-semibold text-emerald-900">{provenance.high_quality_source_count ?? 0}</div>
              </div>
              <div className="rounded bg-white px-2.5 py-1.5 border border-amber-200">
                <div className="text-[10px] text-amber-700">Medium Quality</div>
                <div className="font-semibold text-amber-900">{provenance.medium_quality_source_count ?? 0}</div>
              </div>
              <div className="rounded bg-white px-2.5 py-1.5 border border-slate-200">
                <div className="text-[10px] text-slate-600">Low Quality</div>
                <div className="font-semibold text-slate-800">{provenance.low_quality_source_count ?? 0}</div>
              </div>
              <div className="rounded bg-white px-2.5 py-1.5 border border-rose-200">
                <div className="text-[10px] text-rose-700">Unverified</div>
                <div className="font-semibold text-rose-900">{provenance.unverified_source_count ?? 0}</div>
              </div>
            </div>
          </div>
        )}

        <StringList title="Warnings" items={warnings} tone="amber" />
        <StringList title="Human Review Requirements" items={humanReview} tone="amber" />

        {(citations.length > 0 || extSources.length > 0) && (
          <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 space-y-2.5">
            {citations.length > 0 && (
              <div>
                <div className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold text-[#07372F]">
                  <BookOpen className="size-3.5 text-[#087A5B]" aria-hidden="true" />
                  <span>Evidence Citations ({citations.length})</span>
                </div>
                <ul className="space-y-1 text-xs text-slate-600">
                  {citations.slice(0, 5).map((c, idx) => (
                    <li key={c.citation_id || c.chunk_id || idx} className="truncate">
                      • {c.document_title || c.source_title || c.source_url || c.chunk_id || 'Document citation'}
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {extSources.length > 0 && (
              <div className={citations.length > 0 ? 'border-t border-slate-200 pt-2' : ''}>
                <div className="mb-1.5 text-xs font-semibold text-slate-700">
                  External Web Sources ({extSources.length})
                </div>
                <ul className="space-y-2 text-xs">
                  {extSources.slice(0, 5).map((src, idx) => (
                    <li key={src.url || idx} className="rounded-md border border-slate-200 bg-white p-2.5 space-y-1">
                      <div className="flex flex-wrap items-center justify-between gap-1.5">
                        {src.url ? (
                          <a
                            href={src.url}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-1 font-semibold text-[#087A5B] hover:text-[#064B3C] hover:underline break-all"
                          >
                            <span>{src.title || src.url}</span>
                            <ExternalLink className="size-3 shrink-0" aria-hidden="true" />
                          </a>
                        ) : (
                          <span className="font-semibold text-slate-800">{src.title || 'External Source'}</span>
                        )}
                        <div className="flex flex-wrap items-center gap-1">
                          {src.quality_label && (
                            <StatusBadge value={src.quality_label} label={`Quality: ${src.quality_label}`} className="text-[10px]" />
                          )}
                          {src.freshness_status && (
                            <StatusBadge value={src.freshness_status} className="text-[10px]" />
                          )}
                        </div>
                      </div>
                      <div className="flex flex-wrap gap-x-3 gap-y-0.5 text-[11px] text-slate-500">
                        <span>Publisher: {src.publisher || 'Unspecified'}</span>
                        <span>Authority: {translateTechnicalLabel(src.authority_category || src.source_classification, 'Web Source')}</span>
                        <span>Published: {src.published_date || 'Date unknown'}</span>
                        {src.retrieved_at && <span>Retrieved: {formatTimestamp(src.retrieved_at)}</span>}
                        <span>Status: {translateTechnicalLabel(src.verification_state || 'SEARCH_RESULT_ONLY', 'Web snippet')}</span>
                      </div>
                      {Array.isArray(src.limitations) && src.limitations.length > 0 && (
                        <div className="text-[11px] text-amber-800">
                          Limitation: {src.limitations[0]}
                        </div>
                      )}
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        )}

        {!isSkipped && !isFailed && record.has_data && (
          <div className="flex items-center gap-1.5 text-[11px] text-emerald-700">
            <CheckCircle2 className="size-3.5" aria-hidden="true" />
            <span>Output persisted by backend</span>
          </div>
        )}
      </div>
    </article>
  )
}

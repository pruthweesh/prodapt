import { useCallback, useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import {
  AlertTriangle,
  BookOpen,
  Download,
  FileText,
  RefreshCw,
  ShieldAlert,
  Sparkles,
} from 'lucide-react'
import { extractErrorMessage } from '../api/client'
import {
  downloadPlaybookPdf,
  exportPlaybookPdf,
  generatePlaybook,
  getPipelineStatus,
  getPlaybookByJob,
  regeneratePlaybook,
} from '../api/endpoints'
import { Card, EmptyState, ErrorBanner, LoadingState } from '../components/common/Card'
import { AnalysisRunSelect } from '../components/common/AnalysisRunSelect'
import { StatusBadge } from '../components/common/StatusBadge'
import { SpringInteractive } from '../components/motion/MotionPrimitives'
import { useWorkspace } from '../context/WorkspaceContext'
import { formatScore, formatTimestamp } from '../utils/formatters'

const CLAIM_BADGE_STYLES = {
  FACT: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  RECOMMENDATION: 'bg-[#E8F5EF] text-[#064B3C] border-[#B7DFCE]',
  ASSUMPTION: 'bg-amber-50 text-amber-700 border-amber-200',
  ILLUSTRATIVE_SCENARIO: 'bg-teal-50 text-teal-800 border-teal-200',
}

export function PlaybookPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const initialJobId = searchParams.get('jobId') || ''

  const { jobs, addToast } = useWorkspace()
  const [selectedJobId, setSelectedJobId] = useState(initialJobId || jobs[0]?.job_id || '')
  const [jobStatus, setJobStatus] = useState(null)
  const [playbook, setPlaybook] = useState(null)
  const [activeSectionKey, setActiveSectionKey] = useState('executive_summary')
  const [viewAllSections, setViewAllSections] = useState(false)

  const [loading, setLoading] = useState(false)
  const [generating, setGenerating] = useState(false)
  const [exportingPdf, setExportingPdf] = useState(false)
  const [error, setError] = useState(null)

  const loadJobAndPlaybook = useCallback(async (jobId) => {
    if (!jobId) return
    setLoading(true)
    setError(null)
    try {
      const statusResp = await getPipelineStatus(jobId)
      setJobStatus(statusResp)
      try {
        const pb = await getPlaybookByJob(jobId)
        setPlaybook(pb)
        if (pb?.sections?.length) {
          setActiveSectionKey(pb.sections[0].section_key)
        }
      } catch (pbErr) {
        if (pbErr?.status === 404) {
          setPlaybook(null)
        } else {
          throw pbErr
        }
      }
    } catch (err) {
      setError(extractErrorMessage(err))
      setPlaybook(null)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    if (selectedJobId) {
      loadJobAndPlaybook(selectedJobId)
    }
  }, [selectedJobId, loadJobAndPlaybook])

  const handleSelectJob = (jobId) => {
    setSelectedJobId(jobId)
    if (jobId) {
      setSearchParams({ jobId })
    } else {
      setSearchParams({})
      setJobStatus(null)
      setPlaybook(null)
    }
  }

  const handleGenerate = async ({ allowPartial = false } = {}) => {
    if (!selectedJobId || generating) return
    setGenerating(true)
    setError(null)
    try {
      const pb = await generatePlaybook(selectedJobId, { allow_partial: allowPartial })
      setPlaybook(pb)
      if (pb?.sections?.length) {
        setActiveSectionKey(pb.sections[0].section_key)
      }
      addToast(
        `Expansion Playbook generated (${pb.completion_status}).`,
        pb.completion_status === 'COMPLETE' ? 'success' : 'info',
      )
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setGenerating(false)
    }
  }

  const handleRegenerate = async () => {
    if (!playbook || generating) return
    setGenerating(true)
    setError(null)
    try {
      const pb = await regeneratePlaybook(playbook.playbook_id, {
        regenerate: true,
        allow_partial: playbook.completion_status === 'PARTIAL',
      })
      setPlaybook(pb)
      addToast(`Playbook regenerated (v${pb.version}).`, 'success')
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setGenerating(false)
    }
  }

  const handleExportPdf = async () => {
    if (!playbook || exportingPdf) return
    setExportingPdf(true)
    setError(null)
    try {
      const exportMeta = await exportPlaybookPdf(playbook.playbook_id)
      const resp = await downloadPlaybookPdf(playbook.playbook_id)
      const blob = new Blob([resp.data], { type: 'application/pdf' })
      const url = window.URL.createObjectURL(blob)
      const anchor = document.createElement('a')
      anchor.href = url
      anchor.download = exportMeta.filename || `prodapt_playbook_${playbook.playbook_id}.pdf`
      document.body.appendChild(anchor)
      anchor.click()
      anchor.remove()
      window.URL.revokeObjectURL(url)
      addToast(`Downloaded ${exportMeta.filename}`, 'success')
      setPlaybook((prev) =>
        prev ? { ...prev, has_pdf: true, pdf_filename: exportMeta.filename } : prev,
      )
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setExportingPdf(false)
    }
  }

  const sections = playbook?.sections || []
  const visibleSections = viewAllSections
    ? sections
    : sections.filter((s) => s.section_key === activeSectionKey)

  const pipelineCanGenerate = jobStatus?.status === 'COMPLETED'
  const pipelineFailed = jobStatus?.status === 'FAILED'
  const pipelineInProgressOrCancelled =
    jobStatus && !pipelineCanGenerate && !pipelineFailed

  return (
    <div className="space-y-6">
      {/* Selector & Controls */}
      <Card
        hud
        title="Expansion Playbook & PDF Export"
        subtitle="Synthesizes your product profile, market evidence, and action plan into a shareable 17-section report"
        action={
          playbook && (
            <div className="flex flex-wrap items-center gap-2">
              <SpringInteractive>
                <button
                  type="button"
                  onClick={handleRegenerate}
                  disabled={generating}
                  className="btn-secondary inline-flex items-center gap-1.5 px-3 py-1.5 text-xs disabled:opacity-60"
                >
                  <RefreshCw className={`size-3.5 ${generating ? 'animate-spin' : ''}`} aria-hidden="true" />
                  {generating ? 'Regenerating…' : 'Regenerate'}
                </button>
              </SpringInteractive>
              <SpringInteractive>
                <button
                  type="button"
                  onClick={handleExportPdf}
                  disabled={exportingPdf}
                  className="btn-primary hud-sheen inline-flex items-center gap-1.5 px-3.5 py-1.5 text-xs disabled:opacity-60"
                >
                  <Download className={`size-3.5 ${exportingPdf ? 'animate-bounce' : ''}`} aria-hidden="true" />
                  {exportingPdf ? 'Exporting PDF…' : 'Export & Download PDF'}
                </button>
              </SpringInteractive>
            </div>
          )
        }
      >
        <div className="grid gap-4 sm:grid-cols-3 sm:items-end">
          <div className="sm:col-span-2">
            {jobs.length > 0 ? (
              <AnalysisRunSelect
                id="playbook-job-select"
                label="Analysis Run"
                value={selectedJobId}
                onChange={handleSelectJob}
                emptyLabel="— Select an analysis run —"
              />
            ) : (
              <>
                <label htmlFor="playbook-job-select" className="block text-xs font-semibold text-[#172923]">
                  Analysis Run
                </label>
                <input
                  id="playbook-job-select"
                  type="text"
                  value={selectedJobId}
                  onChange={(e) => handleSelectJob(e.target.value)}
                  placeholder="Enter run ID to load an analysis"
                  className="mt-1 w-full rounded-lg border border-[#cadbd2] px-3 py-2 text-sm"
                />
              </>
            )}
          </div>

          <div className="flex items-center gap-2">
            {selectedJobId && (
              <button
                type="button"
                onClick={() => loadJobAndPlaybook(selectedJobId)}
                disabled={loading}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                <RefreshCw className="size-3.5" aria-hidden="true" />
                Reload
              </button>
            )}
          </div>
        </div>
      </Card>

      {error && (
        <ErrorBanner
          message={error}
          onRetry={selectedJobId ? () => loadJobAndPlaybook(selectedJobId) : undefined}
        />
      )}

      {!selectedJobId ? (
        <EmptyState
          title="No pipeline job selected"
          description="Select or run a 10-agent analysis pipeline first to generate its Expansion Playbook."
          action={
            <Link
              to="/expand"
              className="inline-flex items-center gap-2 rounded-lg bg-[#087A5B] px-4 py-2 text-xs font-semibold text-white hover:bg-[#06634A]"
            >
              Go to Market Expansion
            </Link>
          }
        />
      ) : loading ? (
        <LoadingState label="Loading pipeline status and playbook…" />
      ) : !playbook ? (
        <Card hud title="Playbook Generation" subtitle={`Pipeline Status: ${jobStatus?.status || 'UNKNOWN'}`}>
          {pipelineInProgressOrCancelled && (
            <div className="rounded-lg border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
              <div className="flex items-center gap-2 font-semibold">
                <AlertTriangle className="size-4 shrink-0" aria-hidden="true" />
                Playbook cannot be generated yet
              </div>
              <p className="mt-1 text-xs">
                The selected pipeline is currently in status <strong>{jobStatus.status}</strong>.
                Wait for the 10-agent pipeline to finish before generating the Expansion Playbook.
              </p>
            </div>
          )}

          {pipelineFailed && (
            <div className="space-y-3 rounded-lg border border-rose-200 bg-rose-50 p-4 text-sm text-rose-900">
              <div className="font-semibold">Pipeline Failed</div>
              <p className="text-xs">
                This pipeline ended in FAILED status. You can retry the pipeline or generate an
                explicitly labeled <strong>PARTIAL</strong> playbook from any completed agent outputs.
              </p>
              <button
                type="button"
                onClick={() => handleGenerate({ allowPartial: true })}
                disabled={generating}
                className="inline-flex items-center gap-2 rounded-lg bg-amber-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-amber-700 disabled:opacity-60"
              >
                <Sparkles className="size-3.5" aria-hidden="true" />
                {generating ? 'Generating Partial…' : 'Generate Partial Playbook'}
              </button>
            </div>
          )}

          {pipelineCanGenerate && (
            <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <div className="text-sm text-slate-700">
                Pipeline completed. Generate the 17-section Expansion Playbook from persisted agent outputs.
              </div>
              <button
                type="button"
                onClick={() => handleGenerate({ allowPartial: false })}
                disabled={generating}
                className="inline-flex items-center gap-2 rounded-lg bg-[#087A5B] px-4 py-2 text-xs font-semibold text-white hover:bg-[#06634A] disabled:opacity-60"
              >
                <BookOpen className="size-4" aria-hidden="true" />
                {generating ? 'Generating Playbook…' : 'Generate Expansion Playbook'}
              </button>
            </div>
          )}
        </Card>
      ) : (
        <>
          {/* Playbook Overview Header */}
          <Card
            title={playbook.title}
            subtitle={`Version v${playbook.version} · Generated ${formatTimestamp(playbook.generated_at)}`}
            action={<StatusBadge value={playbook.completion_status} />}
          >
            <div className="space-y-4">
              {playbook.completion_status === 'PARTIAL' && (
                <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
                  <strong>Partial Playbook:</strong> Some agent outputs were missing (
                  {playbook.missing_agents?.join(', ') || 'none'}). Unavailable sections are clearly marked.
                </div>
              )}

              {playbook.human_review_required && (
                <div className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-900">
                  <div className="flex items-center gap-1.5 font-semibold">
                    <ShieldAlert className="size-4 shrink-0" aria-hidden="true" />
                    Human Review Required Before Market Launch
                  </div>
                  <ul className="mt-1 list-disc pl-5 space-y-0.5">
                    {(playbook.human_review_reasons || []).map((reason, idx) => (
                      <li key={idx}>{reason}</li>
                    ))}
                  </ul>
                </div>
              )}

              <div className="grid gap-3 sm:grid-cols-3 lg:grid-cols-6 text-xs">
                <div className="rounded-lg bg-slate-50 p-3">
                  <div className="text-slate-500">Target Market</div>
                  <div className="mt-1 font-semibold text-slate-900">
                    {playbook.target_location || 'Unavailable'}
                  </div>
                </div>
                <div className="rounded-lg bg-slate-50 p-3">
                  <div className="text-slate-500">Launch Readiness</div>
                  <div className="mt-1 font-semibold text-slate-900">
                    {playbook.executive_metrics?.launch_readiness || 'Unavailable'}
                  </div>
                </div>
                <div className="rounded-lg bg-slate-50 p-3">
                  <div className="text-slate-500">Compliance</div>
                  <div className="mt-1 font-semibold text-slate-900">
                    {playbook.executive_metrics?.compliance_status || 'Unavailable'}
                  </div>
                </div>
                <div className="rounded-lg bg-slate-50 p-3">
                  <div className="text-slate-500">Risk Level</div>
                  <div className="mt-1 font-semibold text-slate-900">
                    {playbook.executive_metrics?.overall_risk_level || 'Unavailable'}
                  </div>
                </div>
                <div className="rounded-lg bg-slate-50 p-3">
                  <div className="text-slate-50 p-0 text-slate-500">Top Suitability</div>
                  <div className="mt-1 font-semibold text-slate-900">
                    {formatScore(playbook.executive_metrics?.top_suitability_score)}
                  </div>
                </div>
                <div className="rounded-lg bg-slate-50 p-3">
                  <div className="text-slate-500">Citations</div>
                  <div className="mt-1 font-semibold text-slate-900">
                    {playbook.citations?.length ?? 0}
                  </div>
                </div>
              </div>

              {(playbook.source_quality_summary?.total_citations > 0 ||
                (playbook.source_quality_summary?.fallback_agents || []).length > 0) && (
                <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs space-y-1.5">
                  <div className="font-semibold text-slate-800">Evidence Quality &amp; Execution Provenance</div>
                  <div className="flex flex-wrap gap-2 text-slate-600">
                    <span>High Quality: <strong>{playbook.source_quality_summary?.high_quality ?? 0}</strong></span>
                    <span>Medium: <strong>{playbook.source_quality_summary?.medium_quality ?? 0}</strong></span>
                    <span>Low: <strong>{playbook.source_quality_summary?.low_quality ?? 0}</strong></span>
                    <span>Unverified: <strong>{playbook.source_quality_summary?.unverified ?? 0}</strong></span>
                    {(playbook.source_quality_summary?.fallback_agents || []).length > 0 && (
                      <span className="text-amber-800">
                        · Deterministic fallback: <strong>{playbook.source_quality_summary.fallback_agents.join(', ')}</strong>
                      </span>
                    )}
                  </div>
                </div>
              )}
            </div>
          </Card>

          {/* Section Navigation + Content */}
          <div className="grid min-w-0 gap-6 lg:grid-cols-12">
            {/* Section Sidebar */}
            <div className="min-w-0 space-y-3 lg:col-span-4 lg:sticky lg:top-24 lg:self-start">
              <Card
                title={`Report Sections (${sections.length})`}
                subtitle="Jump to any section or switch to continuous view"
                action={
                  <button
                    type="button"
                    onClick={() => setViewAllSections((v) => !v)}
                    className="text-xs font-semibold text-[#087A5B] hover:underline"
                  >
                    {viewAllSections ? 'Single Section' : 'View All'}
                  </button>
                }
              >
                <nav aria-label="Playbook sections" className="max-h-[65vh] overflow-y-auto space-y-1 pr-1">
                  {sections.map((sec) => {
                    const isActive = !viewAllSections && sec.section_key === activeSectionKey
                    return (
                      <button
                        key={sec.section_key}
                        type="button"
                        onClick={() => {
                          setViewAllSections(false)
                          setActiveSectionKey(sec.section_key)
                        }}
                        className={`flex w-full items-center justify-between gap-2 rounded-lg px-2.5 py-2 text-left text-xs transition-colors ${
                          isActive
                            ? 'bg-[#E8F5EF] font-semibold text-[#064B3C]'
                            : 'text-[#172923] hover:bg-[#F5FAF7]'
                        }`}
                      >
                        <span className="truncate">
                          {sec.section_number}. {sec.title}
                        </span>
                        <StatusBadge value={sec.status} className="shrink-0 text-[10px]" />
                      </button>
                    )
                  })}
                </nav>
              </Card>
            </div>

            {/* Active Section(s) Detail */}
            <div className="min-w-0 space-y-5 lg:col-span-8">
              {visibleSections.map((sec) => (
                <Card
                  key={sec.section_key}
                  title={`${sec.section_number}. ${sec.title}`}
                  subtitle={sec.summary}
                  action={<StatusBadge value={sec.status} />}
                >
                  <div className="space-y-4">
                    {sec.warnings?.length > 0 && (
                      <div className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800 space-y-1">
                        {sec.warnings.map((w, idx) => (
                          <div key={idx}>• {w}</div>
                        ))}
                      </div>
                    )}

                    {sec.items?.length > 0 && (
                      <div className="space-y-2">
                        {sec.items.map((item, idx) => (
                          <div
                            key={idx}
                            className="rounded-lg border border-slate-200 bg-slate-50/70 p-3 text-xs"
                          >
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <span className="font-semibold text-slate-900">{item.label}</span>
                              <div className="flex flex-wrap items-center gap-1.5">
                                <span
                                  className={`rounded-full border px-2 py-0.5 text-[10px] font-semibold ${
                                    CLAIM_BADGE_STYLES[item.claim_type] ||
                                    'bg-slate-100 text-slate-700 border-slate-200'
                                  }`}
                                >
                                  {item.claim_type}
                                </span>
                                {item.confidence && (
                                  <span className="text-[10px] text-slate-500">
                                    Confidence: {item.confidence}
                                  </span>
                                )}
                                {item.human_review_required && (
                                  <span className="rounded-full bg-rose-100 px-2 py-0.5 text-[10px] font-semibold text-rose-700">
                                    Review Required
                                  </span>
                                )}
                              </div>
                            </div>
                            <div className="mt-1 break-words text-slate-700">{item.value}</div>
                            {item.note && (
                              <div className="mt-1 break-words text-[11px] text-slate-500">{item.note}</div>
                            )}
                          </div>
                        ))}
                      </div>
                    )}

                    {sec.tables?.map((tbl, tIdx) => (
                      <div key={tIdx} className="space-y-2">
                        <div className="flex items-center justify-between gap-2">
                          <h4 className="text-xs font-semibold text-slate-800">{tbl.title}</h4>
                          {tbl.is_illustrative && (
                            <span className="rounded-full bg-amber-50 border border-amber-200 px-2 py-0.5 text-[10px] font-semibold text-amber-800">
                              Illustrative Only (Not a Forecast)
                            </span>
                          )}
                        </div>
                        <div className="overflow-x-auto rounded-lg border border-slate-200">
                          <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
                            <thead className="bg-slate-100 text-slate-700">
                              <tr>
                                {tbl.columns.map((col, cIdx) => (
                                  <th key={cIdx} className="px-3 py-2 font-semibold">
                                    {col}
                                  </th>
                                ))}
                              </tr>
                            </thead>
                            <tbody className="divide-y divide-slate-100 bg-white">
                              {tbl.rows.map((row, rIdx) => (
                                <tr key={rIdx}>
                                  {row.map((cell, cIdx) => (
                                    <td key={cIdx} className="px-3 py-2 text-slate-700 align-top">
                                      {cell}
                                    </td>
                                  ))}
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                      </div>
                    ))}

                    {sec.missing_data_notes?.length > 0 && (
                      <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs text-slate-600 space-y-1">
                        <div className="font-semibold text-slate-700">Unavailable / Data Gaps</div>
                        {sec.missing_data_notes.map((note, idx) => (
                          <div key={idx}>• {note}</div>
                        ))}
                      </div>
                    )}
                  </div>
                </Card>
              ))}

              {/* Citations Card */}
              <Card
                title="Evidence & Citations"
                subtitle={`${playbook.citations?.length || 0} cited sources preserved across pipeline agents`}
              >
                {playbook.citations?.length > 0 ? (
                  <div className="space-y-2 text-xs">
                    {playbook.citations.map((cit) => (
                      <div
                        key={cit.citation_key}
                        className="flex min-w-0 flex-col gap-2 rounded-lg border border-slate-200 p-3 sm:flex-row sm:items-start sm:justify-between"
                      >
                        <div className="min-w-0 flex-1 space-y-1">
                          <div className="flex flex-wrap items-center gap-1.5">
                            <span className="break-words font-semibold text-slate-900">
                              [{cit.citation_key}] {cit.source_title || 'Untitled Source'}
                            </span>
                            {cit.quality_label && (
                              <StatusBadge value={cit.quality_label} label={`Quality: ${cit.quality_label}`} className="text-[10px]" />
                            )}
                            {cit.freshness_status && (
                              <StatusBadge value={cit.freshness_status} className="text-[10px]" />
                            )}
                          </div>
                          <div className="break-words text-slate-500">
                            {cit.publisher || 'Unspecified publisher'} ·{' '}
                            {cit.authority_category || cit.source_type || 'KB'} ·{' '}
                            Published: {cit.publication_date || 'Date unknown'} ·{' '}
                            Agents: {(cit.agent_sources || []).join(', ')}
                            {cit.verification_state
                              ? ` · Verification: ${String(cit.verification_state).replace(/_/g, ' ')}`
                              : ''}
                          </div>
                          {Array.isArray(cit.limitations) && cit.limitations.length > 0 && (
                            <div className="text-[11px] text-amber-800">
                              Limitation: {cit.limitations[0]}
                            </div>
                          )}
                        </div>
                        {cit.source_url && (
                          <a
                            href={cit.source_url}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex shrink-0 items-center gap-1 text-[#087A5B] hover:underline"
                          >
                            <FileText className="size-3.5" aria-hidden="true" />
                            Source
                          </a>
                        )}
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="text-xs text-slate-500">
                    No Knowledge Base citations were recorded for this pipeline run.
                  </p>
                )}
              </Card>
            </div>
          </div>
        </>
      )}
    </div>
  )
}

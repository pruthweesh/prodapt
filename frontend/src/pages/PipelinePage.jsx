import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { BookOpen, Play, RefreshCw, RotateCcw, Square } from 'lucide-react'
import { extractErrorMessage } from '../api/client'
import {
  cancelPipeline,
  rerunPipelineAgents,
  retryPipeline,
  startPipeline,
} from '../api/endpoints'
import { AgentResultCard } from '../components/agents/AgentResultCard'
import { AgentWorkflowVisualizer } from '../components/agents/AgentWorkflowVisualizer'
import { Card, EmptyState, ErrorBanner, LoadingState } from '../components/common/Card'
import { AnalysisRunSelect } from '../components/common/AnalysisRunSelect'
import { StatusBadge } from '../components/common/StatusBadge'
import { EXPANDED_INDIAN_STATES, PIPELINE_AGENTS } from '../constants/agents'
import { useWorkspace } from '../context/WorkspaceContext'
import { usePipelinePolling } from '../hooks/usePipelinePolling'
import { formatAnalysisRunName, formatRunSubtitle, formatTimestamp } from '../utils/formatters'

export function PipelinePage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const initialJobId = searchParams.get('jobId') || ''
  const initialProductId = searchParams.get('productId') || ''

  const { products, jobs, registerJob, addToast } = useWorkspace()

  const [selectedProductId, setSelectedProductId] = useState(
    initialProductId || products[0]?.id || '',
  )
  const [targetState, setTargetState] = useState('')
  const [targetCity, setTargetCity] = useState('')
  const [activeJobId, setActiveJobId] = useState(initialJobId || jobs[0]?.job_id || '')

  const [starting, setStarting] = useState(false)
  const [actionLoading, setActionLoading] = useState(false)
  const [actionError, setActionError] = useState(null)

  const [rerunAgents, setRerunAgents] = useState([])
  const [includeDownstream, setIncludeDownstream] = useState(true)

  const { statusData, resultsData, loading, error, refresh } = usePipelinePolling(
    activeJobId,
    {
      intervalMs: 3000,
      onStatusUpdate: (nextStatus) => registerJob(nextStatus),
    },
  )

  useEffect(() => {
    if (initialJobId && initialJobId !== activeJobId) {
      setActiveJobId(initialJobId)
    }
  }, [initialJobId, activeJobId])

  const handleStartPipeline = async (e) => {
    e.preventDefault()
    if (starting) return
    if (!selectedProductId.trim()) {
      setActionError('Select or enter a Product ID to start the pipeline.')
      return
    }

    setActionError(null)
    setStarting(true)
    try {
      const created = await startPipeline({
        product_id: selectedProductId.trim(),
        target_state: targetState || null,
        target_city: targetCity.trim() || null,
      })
      registerJob(created)
      setActiveJobId(created.job_id)
      setSearchParams({ jobId: created.job_id })
      addToast(`Pipeline started (Job ${created.job_id.slice(0, 8)}…)`, 'success')
    } catch (err) {
      setActionError(extractErrorMessage(err))
    } finally {
      setStarting(false)
    }
  }

  const toggleRerunAgent = (agentId) => {
    setRerunAgents((prev) =>
      prev.includes(agentId) ? prev.filter((id) => id !== agentId) : [...prev, agentId],
    )
  }

  const handleScopedRerun = async () => {
    if (!activeJobId || actionLoading) return
    if (rerunAgents.length === 0) {
      setActionError('Select at least one agent to rerun.')
      return
    }
    setActionError(null)
    setActionLoading(true)
    try {
      const resp = await rerunPipelineAgents(activeJobId, {
        agents: rerunAgents,
        include_downstream: includeDownstream,
      })
      addToast(resp.message || 'Scoped rerun queued.', 'success')
      await refresh()
    } catch (err) {
      setActionError(extractErrorMessage(err))
    } finally {
      setActionLoading(false)
    }
  }

  const handleRetry = async () => {
    if (!activeJobId || actionLoading) return
    setActionError(null)
    setActionLoading(true)
    try {
      await retryPipeline(activeJobId, { force: false })
      addToast('Pipeline retry queued.', 'success')
      await refresh()
    } catch (err) {
      setActionError(extractErrorMessage(err))
    } finally {
      setActionLoading(false)
    }
  }

  const handleCancel = async () => {
    if (!activeJobId || actionLoading) return
    setActionError(null)
    setActionLoading(true)
    try {
      await cancelPipeline(activeJobId)
      addToast('Pipeline job cancelled.', 'info')
      await refresh()
    } catch (err) {
      setActionError(extractErrorMessage(err))
    } finally {
      setActionLoading(false)
    }
  }

  const meta = statusData?.pipeline_metadata || {}
  const completedAgents = new Set(meta.completed_agents || [])
  const failedAgents = new Set(meta.failed_agents || [])
  const skippedAgents = new Set(meta.skipped_agents || [])
  const currentStage = statusData?.current_stage || null

  return (
    <div className="space-y-6">
      {/* Start Pipeline Form */}
      <Card
        title="Analyze Product Across 10 Specialized Stages"
        subtitle="Select a product and optional target region to start an expansion analysis"
      >
        <form onSubmit={handleStartPipeline} className="grid gap-4 sm:grid-cols-4 sm:items-end">
          <div className="sm:col-span-2">
            <label htmlFor="pipeline-product-id" className="block text-xs font-semibold text-slate-700">
              Product
            </label>
            {products.length > 0 ? (
              <select
                id="pipeline-product-id"
                value={selectedProductId}
                onChange={(e) => setSelectedProductId(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              >
                <option value="">— Select registered product —</option>
                {products.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name} ({p.product_type})
                  </option>
                ))}
              </select>
            ) : (
              <input
                id="pipeline-product-id"
                type="text"
                value={selectedProductId}
                onChange={(e) => setSelectedProductId(e.target.value)}
                placeholder="Paste registered Product UUID"
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            )}
          </div>

          <div>
            <label htmlFor="pipeline-target-state" className="block text-xs font-semibold text-slate-700">
              Target State (Optional)
            </label>
            <input
              id="pipeline-target-state"
              type="text"
              list="pipeline-state-suggestions"
              value={targetState}
              onChange={(e) => setTargetState(e.target.value)}
              placeholder="Auto (Recommender) or state"
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            />
            <datalist id="pipeline-state-suggestions">
              {EXPANDED_INDIAN_STATES.map((st) => (
                <option key={st} value={st} />
              ))}
            </datalist>
          </div>

          <div>
            <button
              type="submit"
              disabled={starting}
              className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-[#087A5B] px-4 py-2.5 text-sm font-semibold text-white hover:bg-[#06634A] disabled:opacity-60"
            >
              <Play className="size-4" aria-hidden="true" />
              {starting ? 'Starting…' : 'Analyze Product & Markets'}
            </button>
          </div>

          <div className="sm:col-span-2">
            <label htmlFor="pipeline-target-city" className="block text-xs font-semibold text-slate-700">
              Target City (Optional)
            </label>
            <input
              id="pipeline-target-city"
              type="text"
              value={targetCity}
              onChange={(e) => setTargetCity(e.target.value)}
              placeholder="e.g. Bengaluru"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
        </form>
      </Card>

      {(actionError || error) && <ErrorBanner message={actionError || error} onRetry={refresh} />}

      {/* Active Job Tracker */}
      <Card
        title={
          activeJobId
            ? formatAnalysisRunName(statusData || jobs.find((j) => j.job_id === activeJobId), products)
            : 'Analysis Run Tracker'
        }
        subtitle={
          activeJobId
            ? formatRunSubtitle(statusData || jobs.find((j) => j.job_id === activeJobId)) || 'Track stage progress and re-run options'
            : 'Select a saved analysis run or start one above'
        }
        action={
          activeJobId && (
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={refresh}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                <RefreshCw className="size-3.5" aria-hidden="true" />
                Refresh
              </button>
              <button
                type="button"
                onClick={handleRetry}
                disabled={
                  actionLoading ||
                  !statusData ||
                  (statusData.status !== 'FAILED' && statusData.status !== 'CANCELLED')
                }
                className="inline-flex items-center gap-1.5 rounded-lg border border-amber-300 bg-amber-50 px-3 py-1.5 text-xs font-semibold text-amber-800 hover:bg-amber-100 disabled:opacity-40"
              >
                <RotateCcw className="size-3.5" aria-hidden="true" />
                Retry Failed
              </button>
              <button
                type="button"
                onClick={handleCancel}
                disabled={actionLoading || !statusData || statusData.status === 'COMPLETED' || statusData.status === 'CANCELLED'}
                className="inline-flex items-center gap-1.5 rounded-lg border border-rose-300 bg-rose-50 px-3 py-1.5 text-xs font-semibold text-rose-700 hover:bg-rose-100 disabled:opacity-40"
              >
                <Square className="size-3.5" aria-hidden="true" />
                Cancel
              </button>
              {statusData && (statusData.status === 'COMPLETED' || statusData.status === 'FAILED') && (
                <Link
                  to={`/playbook?jobId=${encodeURIComponent(activeJobId)}`}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-[#087A5B] px-3 py-1.5 text-xs font-semibold text-white hover:bg-[#06634A]"
                >
                  <BookOpen className="size-3.5" aria-hidden="true" />
                  Expansion Playbook
                </Link>
              )}
            </div>
          )
        }
      >
        {jobs.length > 0 && (
          <div className="mb-5 max-w-lg">
            <AnalysisRunSelect
              id="pipeline-run-select"
              label="Select Analysis Run"
              value={activeJobId}
              onChange={(val) => {
                setActiveJobId(val)
                if (val) setSearchParams({ jobId: val })
              }}
              emptyLabel="— Select a saved analysis run —"
            />
          </div>
        )}

        {!activeJobId ? (
          <EmptyState
            title="No active pipeline job selected"
            description="Start a new pipeline above to track the 10-agent execution lifecycle."
          />
        ) : loading && !statusData ? (
          <LoadingState label="Loading pipeline status…" />
        ) : statusData ? (
          <div className="space-y-5">
            <div className="grid gap-3 sm:grid-cols-4 text-xs">
              <div className="rounded-lg bg-slate-50 p-3">
                <div className="text-slate-500">Status</div>
                <div className="mt-1">
                  <StatusBadge value={statusData.status} />
                </div>
              </div>
              <div className="rounded-lg bg-slate-50 p-3">
                <div className="text-slate-500">Current Stage</div>
                <div className="mt-1 font-semibold text-slate-900">
                  {statusData.current_stage || '—'}
                </div>
              </div>
              <div className="rounded-lg bg-slate-50 p-3">
                <div className="text-slate-500">Started</div>
                <div className="mt-1 font-medium text-slate-900">
                  {formatTimestamp(statusData.started_at)}
                </div>
              </div>
              <div className="rounded-lg bg-slate-50 p-3">
                <div className="text-slate-500">Finished</div>
                <div className="mt-1 font-medium text-slate-900">
                  {formatTimestamp(statusData.finished_at)}
                </div>
              </div>
            </div>

            {statusData.error_message && (
              <ErrorBanner message={statusData.error_message} />
            )}

            {/* 10-Agent Topological Flow */}
            <AgentWorkflowVisualizer
              agentStatuses={Object.fromEntries(
                PIPELINE_AGENTS.map((agent) => {
                  const summaryEntry = statusData.agent_summary?.[agent.id]
                  let st = summaryEntry?.status || 'PENDING'
                  if (failedAgents.has(agent.id)) st = 'FAILED'
                  else if (completedAgents.has(agent.id)) st = 'COMPLETED'
                  else if (skippedAgents.has(agent.id)) st = 'SKIPPED'
                  else if (currentStage === agent.id && statusData.status === 'RUNNING') st = 'RUNNING'
                  return [agent.id, st]
                }),
              )}
              currentStage={currentStage}
            />

            {/* 10-Agent Progress & Scoped Rerun Selector */}
            <div>
              <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-xs font-semibold uppercase tracking-wide text-[#64756D]">
                  10-Agent Progress &amp; Re-run Selection
                </h3>
                <div className="flex items-center gap-3 text-xs">
                  <label className="inline-flex items-center gap-1.5 text-[#172923]">
                    <input
                      type="checkbox"
                      checked={includeDownstream}
                      onChange={(e) => setIncludeDownstream(e.target.checked)}
                      className="rounded border-[#cadbd2] text-[#087A5B] focus:ring-[#087A5B]"
                    />
                    Include dependent stages
                  </label>
                  <button
                    type="button"
                    onClick={handleScopedRerun}
                    disabled={actionLoading || rerunAgents.length === 0 || statusData.status === 'RUNNING'}
                    className="rounded-lg border border-[#DCE8E1] bg-[#E8F5EF] px-3 py-1.5 text-xs font-semibold text-[#064B3C] hover:bg-[#d8efe4] disabled:opacity-40"
                  >
                    Rerun Selected ({rerunAgents.length})
                  </button>
                </div>
              </div>

              <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-5">
                {PIPELINE_AGENTS.map((agent) => {
                  const summaryEntry = statusData.agent_summary?.[agent.id]
                  let agentStatus = summaryEntry?.status || 'PENDING'
                  if (failedAgents.has(agent.id)) agentStatus = 'FAILED'
                  else if (completedAgents.has(agent.id)) agentStatus = 'COMPLETED'
                  else if (skippedAgents.has(agent.id)) agentStatus = 'SKIPPED'
                  else if (currentStage === agent.id && statusData.status === 'RUNNING') agentStatus = 'RUNNING'

                  const checked = rerunAgents.includes(agent.id)

                  return (
                    <label
                      key={agent.id}
                      className={`flex cursor-pointer flex-col justify-between gap-2 rounded-lg border p-3 text-xs transition ${
                        checked
                          ? 'border-[#087A5B] bg-[#E8F5EF]/70'
                          : 'border-[#DCE8E1] bg-white hover:bg-[#F5FAF7]'
                      }`}
                    >
                      <div className="flex items-start justify-between gap-2">
                        <span className="font-semibold text-[#07372F]">{agent.label}</span>
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={() => toggleRerunAgent(agent.id)}
                          aria-label={`Select ${agent.label} for rerun`}
                          className="mt-0.5 rounded border-[#cadbd2] text-[#087A5B]"
                        />
                      </div>
                      <div className="flex items-center justify-between gap-1">
                        <StatusBadge value={agentStatus} />
                        {agent.parallelGroup && (
                          <span className="text-[10px] font-medium text-[#087A5B]">Parallel</span>
                        )}
                      </div>
                    </label>
                  )
                })}
              </div>
            </div>
          </div>
        ) : null}
      </Card>

      {/* Persisted Results */}
      {resultsData && resultsData.agents && resultsData.agents.length > 0 && (
        <div className="space-y-4">
          <h2 className="text-base font-bold text-slate-900">
            Persisted Agent Outputs ({resultsData.total_outputs})
          </h2>
          <div className="grid gap-4 lg:grid-cols-2">
            {resultsData.agents.map((record) => (
              <AgentResultCard key={record.output_id} record={record} />
            ))}
          </div>
        </div>
      )}
    </div>
  )
}

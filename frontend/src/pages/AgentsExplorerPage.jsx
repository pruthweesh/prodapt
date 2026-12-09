import { useEffect, useState } from 'react'
import { Bot } from 'lucide-react'
import { extractErrorMessage } from '../api/client'
import { getPipelineResults } from '../api/endpoints'
import { AgentResultCard } from '../components/agents/AgentResultCard'
import { AgentWorkflowVisualizer } from '../components/agents/AgentWorkflowVisualizer'
import { Card, EmptyState, ErrorBanner, LoadingState } from '../components/common/Card'
import { AnalysisRunSelect } from '../components/common/AnalysisRunSelect'
import { StatusBadge } from '../components/common/StatusBadge'
import { PIPELINE_AGENTS } from '../constants/agents'
import { useWorkspace } from '../context/WorkspaceContext'

export function AgentsExplorerPage() {
  const { jobs } = useWorkspace()
  const [selectedJobId, setSelectedJobId] = useState(jobs[0]?.job_id || '')
  const [results, setResults] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  useEffect(() => {
    if (!selectedJobId) {
      setResults(null)
      return
    }
    let active = true
    setLoading(true)
    setError(null)
    getPipelineResults(selectedJobId)
      .then((res) => {
        if (active) setResults(res)
      })
      .catch((err) => {
        if (active) setError(extractErrorMessage(err))
      })
      .finally(() => {
        if (active) setLoading(false)
      })

    return () => {
      active = false
    }
  }, [selectedJobId])

  const outputsByAgent = {}
  for (const row of results?.agents || []) {
    outputsByAgent[row.agent_name] = row
  }

  return (
    <div className="space-y-6">
      <Card
        title="10-Agent Analysis Results"
        subtitle="Structured outputs, evidence citations, warnings, and human-review requirements"
      >
        <div className="max-w-lg">
          <AnalysisRunSelect
            id="agents-job-select"
            label="Analysis Run"
            value={selectedJobId}
            onChange={setSelectedJobId}
            emptyLabel="— Select an analysis run —"
          />
        </div>

        {error && (
          <div className="mt-4">
            <ErrorBanner message={error} />
          </div>
        )}
      </Card>

      {loading ? (
        <LoadingState label="Loading agent outputs…" />
      ) : !selectedJobId ? (
        <EmptyState
          icon={Bot}
          title="Select an analysis run to inspect all 10 agents"
          description="View individual findings, confidence ratings, warnings, and supporting citations for each stage."
        />
      ) : (
        <div className="space-y-6">
          <AgentWorkflowVisualizer
            agentStatuses={Object.fromEntries(
              PIPELINE_AGENTS.map((agent) => [
                agent.id,
                outputsByAgent[agent.id]?.status || 'PENDING',
              ]),
            )}
          />
          <div className="grid gap-4 lg:grid-cols-2">
            {PIPELINE_AGENTS.map((agent) => {
              const record = outputsByAgent[agent.id]
              if (record) {
                return <AgentResultCard key={agent.id} record={record} />
              }
              return (
                <article
                  key={agent.id}
                  className="rounded-xl border border-dashed border-slate-300 bg-slate-50/60 p-5"
                >
                  <div className="flex items-center justify-between gap-2">
                    <h3 className="text-sm font-semibold text-slate-800">{agent.label}</h3>
                    <StatusBadge value="PENDING" />
                  </div>
                  <p className="mt-1 text-xs text-slate-500">{agent.description}</p>
                  <p className="mt-3 text-xs text-slate-400">
                    No persisted output available for this job yet.
                  </p>
                </article>
              )
            })}
          </div>
        </div>
      )}
    </div>
  )
}

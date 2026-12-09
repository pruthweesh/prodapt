import { useMemo, useState } from 'react'
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Cpu,
  GitBranch,
  Loader2,
  SkipForward,
} from 'lucide-react'
import { AGENT_MAP, PIPELINE_AGENTS } from '../../constants/agents'
import { StatusBadge } from '../common/StatusBadge'

const STAGE_GROUPS = [
  { stage: 1, title: 'Profiling', parallel: false },
  { stage: 2, title: 'Markets', parallel: false },
  { stage: 3, title: 'Culture & Geo', parallel: true },
  { stage: 4, title: 'Analogs', parallel: false },
  { stage: 5, title: 'Creative', parallel: false },
  { stage: 6, title: 'Visuals', parallel: false },
  { stage: 7, title: 'Compliance & Risk', parallel: true },
  { stage: 8, title: 'Growth', parallel: false },
]

function statusStyle(status) {
  switch (String(status || 'PENDING').toUpperCase()) {
    case 'COMPLETED':
      return {
        card: 'border-emerald-300/90 bg-emerald-50/75 text-emerald-950 shadow-xs',
        icon: CheckCircle2,
        iconClass: 'text-emerald-600',
        line: '#10b981',
      }
    case 'RUNNING':
      return {
        card: 'border-[#00A878] bg-[#E8F5EF] text-[#064B3C] shadow-md ring-2 ring-[#00A878]/25',
        icon: Loader2,
        iconClass: 'text-[#087A5B] animate-spin',
        line: '#00A878',
      }
    case 'FAILED':
      return {
        card: 'border-rose-300 bg-rose-50/85 text-rose-950',
        icon: AlertTriangle,
        iconClass: 'text-rose-600',
        line: '#f43f5e',
      }
    case 'SKIPPED':
      return {
        card: 'border-slate-300 bg-slate-100/80 text-slate-600',
        icon: SkipForward,
        iconClass: 'text-slate-500',
        line: '#94a3b8',
      }
    default:
      return {
        card: 'border-[#D8E6DF] bg-white text-[#172923]',
        icon: Clock,
        iconClass: 'text-slate-400',
        line: '#cbd5e1',
      }
  }
}

/**
 * Interactive DAG visualization strictly for the 10 canonical Prodapt business-analysis agents.
 * Displays actual backend agent execution states, stage dependencies, and parallel execution tracks.
 */
export function AgentWorkflowVisualizer({
  agentStatuses = {},
  currentStage = null,
  activeAgentId = null,
  onSelectAgent = null,
  selectedForRerun = null,
  onToggleRerun = null,
  title = '10-Agent Orchestration Graph',
  subtitle = 'Live topological execution flow across the 10 specialized Prodapt agents (AI Copilot runs separately).',
}) {
  const [focusedId, setFocusedId] = useState(
    () => activeAgentId || PIPELINE_AGENTS[0].id,
  )

  const resolvedActive = activeAgentId || focusedId

  const counts = useMemo(() => {
    let completed = 0
    let running = 0
    let failed = 0
    let skipped = 0
    for (const a of PIPELINE_AGENTS) {
      const st = String(agentStatuses?.[a.id] || 'PENDING').toUpperCase()
      if (st === 'COMPLETED') completed += 1
      else if (st === 'RUNNING') running += 1
      else if (st === 'FAILED') failed += 1
      else if (st === 'SKIPPED') skipped += 1
    }
    return {
      completed,
      running,
      failed,
      skipped,
      pending: PIPELINE_AGENTS.length - completed - running - failed - skipped,
    }
  }, [agentStatuses])

  const selectedAgent = AGENT_MAP[resolvedActive] || PIPELINE_AGENTS[0]
  const selectedStatus = String(agentStatuses?.[selectedAgent.id] || 'PENDING').toUpperCase()

  return (
    <section
      data-testid="agent-workflow-visualizer"
      className="hud-panel hud-corners overflow-hidden rounded-2xl shadow-xs"
    >
      <header className="flex flex-wrap items-center justify-between gap-3 border-b border-[#D8E6DF] bg-[#F5FAF7]/80 px-5 py-3.5 backdrop-blur-sm">
        <div className="min-w-0">
          <div className="hud-micro-label mb-1">ORCHESTRATOR // DAG</div>
          <div className="flex items-center gap-2">
            <Cpu className="size-4 text-[#087A5B]" aria-hidden="true" />
            <h3 className="text-sm font-semibold text-[#07372F]">{title}</h3>
            <span className="rounded-full bg-[#E8F5EF] px-2 py-0.5 text-[10px] font-semibold text-[#064B3C] tabular-nums">
              10 Agents
            </span>
          </div>
          {subtitle && <p className="mt-0.5 text-xs text-[#64756D]">{subtitle}</p>}
        </div>

        <div className="flex flex-wrap items-center gap-2 text-[11px] font-medium tabular-nums">
          <span className="rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 text-emerald-700">
            {counts.completed} Completed
          </span>
          {counts.running > 0 && (
            <span className="rounded-full border border-[#B7DFCE] bg-[#E8F5EF] px-2.5 py-0.5 text-[#064B3C]">
              {counts.running} Running
            </span>
          )}
          {counts.failed > 0 && (
            <span className="rounded-full border border-rose-200 bg-rose-50 px-2.5 py-0.5 text-rose-700">
              {counts.failed} Failed
            </span>
          )}
          <span className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-0.5 text-slate-600">
            {counts.pending} Pending
          </span>
        </div>
      </header>

      {/* Scrollable DAG Stages */}
      <div className="overflow-x-auto telemetry-grid p-4 sm:p-5">
        <div className="flex min-w-[820px] items-stretch gap-2">
          {STAGE_GROUPS.map((grp, grpIdx) => {
            const stageAgents = PIPELINE_AGENTS.filter((a) => a.stage === grp.stage)
            const nextStageAgents =
              grpIdx < STAGE_GROUPS.length - 1
                ? PIPELINE_AGENTS.filter((a) => a.stage === STAGE_GROUPS[grpIdx + 1].stage)
                : []
            const stageCompleted = stageAgents.some(
              (a) => String(agentStatuses?.[a.id] || '').toUpperCase() === 'COMPLETED',
            )
            const nextRunning = nextStageAgents.some(
              (a) => String(agentStatuses?.[a.id] || '').toUpperCase() === 'RUNNING',
            )
            const edgeStroke = nextRunning
              ? '#00A878'
              : stageCompleted
                ? '#10b981'
                : '#cbd5e1'

            return (
              <div key={grp.stage} className="flex flex-1 items-center gap-1.5 min-w-0">
                <div className="flex w-full flex-col gap-2">
                  <div className="flex items-center justify-between px-1">
                    <span className="text-[10px] font-semibold uppercase tracking-wider text-[#64756D]">
                      Stage {grp.stage}
                    </span>
                    {grp.parallel && (
                      <span className="inline-flex items-center gap-0.5 rounded bg-teal-50 px-1.5 py-0.5 text-[9px] font-semibold text-teal-700">
                        <GitBranch className="size-2.5" aria-hidden="true" />
                        Parallel
                      </span>
                    )}
                  </div>

                  <div className="flex flex-col gap-2">
                    {stageAgents.map((agent) => {
                      const rawStatus = String(
                        agentStatuses?.[agent.id] ||
                          (currentStage === agent.id ? 'RUNNING' : 'PENDING'),
                      ).toUpperCase()
                      const st = statusStyle(rawStatus)
                      const Icon = st.icon
                      const isSelected = resolvedActive === agent.id
                      const rerunChecked = Boolean(selectedForRerun?.includes(agent.id))

                      return (
                        <div
                          key={agent.id}
                          onClick={() => {
                            setFocusedId(agent.id)
                            onSelectAgent?.(agent.id)
                          }}
                          role="button"
                          tabIndex={0}
                          onKeyDown={(e) => {
                            if (e.key === 'Enter' || e.key === ' ') {
                              e.preventDefault()
                              setFocusedId(agent.id)
                              onSelectAgent?.(agent.id)
                            }
                          }}
                          className={`hud-sheen group relative cursor-pointer rounded-xl border p-2.5 text-left transition-all focus:outline-none focus:ring-2 focus:ring-[#087A5B]/45 active:scale-[0.98] ${
                            st.card
                          } ${isSelected ? 'ring-2 ring-[#087A5B] shadow-md' : 'hover:-translate-y-0.5 hover:shadow-sm'}`}
                        >
                          <div className="flex items-start justify-between gap-1.5">
                            <div className="flex min-w-0 items-center gap-1.5">
                              <Icon className={`size-3.5 shrink-0 ${st.iconClass}`} aria-hidden="true" />
                              <span className="truncate text-xs font-semibold">{agent.label}</span>
                            </div>
                            {onToggleRerun && (
                              <input
                                type="checkbox"
                                checked={rerunChecked}
                                onChange={(e) => {
                                  e.stopPropagation()
                                  onToggleRerun(agent.id)
                                }}
                                onClick={(e) => e.stopPropagation()}
                                aria-label={`Select ${agent.label} for rerun`}
                                className="size-3.5 shrink-0 rounded border-slate-300 text-[#087A5B] focus:ring-[#087A5B]"
                              />
                            )}
                          </div>
                          <div className="mt-1.5 flex items-center justify-between gap-1">
                            <span className="text-[10px] font-medium opacity-75">
                              {rawStatus.replace(/_/g, ' ')}
                            </span>
                            {agent.mandatory && (
                              <span className="rounded bg-[#087A5B]/10 px-1 py-0.2 text-[9px] font-semibold text-[#064B3C]">
                                Core
                              </span>
                            )}
                          </div>
                        </div>
                      )
                    })}
                  </div>
                </div>

                {/* Animated connector arrow between stages */}
                {grpIdx < STAGE_GROUPS.length - 1 && (
                  <svg
                    width="20"
                    height="24"
                    viewBox="0 0 20 24"
                    className="shrink-0"
                    aria-hidden="true"
                  >
                    <line
                      x1="0"
                      y1="12"
                      x2="15"
                      y2="12"
                      stroke={edgeStroke}
                      strokeWidth="2"
                      className={nextRunning ? 'animate-dash-flow' : ''}
                    />
                    <polygon points="14,8 20,12 14,16" fill={edgeStroke} />
                  </svg>
                )}
              </div>
            )
          })}
        </div>
      </div>

      {/* Selected Agent Inspector */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[#D8E6DF] bg-[#F5FAF7]/65 px-5 py-3 text-xs">
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-semibold text-[#07372F]">{selectedAgent.label}</span>
            <StatusBadge value={selectedStatus} />
            <span className="text-[11px] text-[#64756D]">Stage {selectedAgent.stage}</span>
          </div>
          <p className="mt-1 text-xs text-[#5B6E66]">{selectedAgent.description}</p>
        </div>
        <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-[#64756D]">
          <span className="font-medium text-[#07372F]">Inputs from:</span>
          {selectedAgent.dependencies.length > 0 ? (
            selectedAgent.dependencies.slice(0, 4).map((dep) => (
              <span
                key={dep}
                className="rounded-md border border-[#D8E6DF] bg-white px-2 py-0.5 text-[10px]"
              >
                {AGENT_MAP[dep]?.label || dep}
              </span>
            ))
          ) : (
            <span className="rounded-md border border-[#D8E6DF] bg-white px-2 py-0.5 text-[10px]">
              Confirmed Product Context
            </span>
          )}
          {selectedAgent.dependencies.length > 4 && (
            <span className="text-[10px]">+{selectedAgent.dependencies.length - 4} more</span>
          )}
        </div>
      </div>
    </section>
  )
}

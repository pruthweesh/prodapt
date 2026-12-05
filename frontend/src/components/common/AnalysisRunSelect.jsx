import { useMemo, useState } from 'react'
import { ChevronDown, Search } from 'lucide-react'
import { useWorkspace } from '../../context/WorkspaceContext'
import { formatAnalysisRunName, formatRunSubtitle, formatShortDate } from '../../utils/formatters'

/**
 * Searchable human-readable selector for analysis runs.
 * Presents Product Name + Analysis Method + Date + Status rather than raw UUIDs,
 * while optionally allowing users to inspect the underlying Run ID under Technical Details.
 */
export function AnalysisRunSelect({
  id = 'analysis-run-select',
  label = 'Analysis Run',
  value = '',
  onChange,
  jobs = null,
  emptyLabel = '— Select an analysis run —',
  allowSearch = true,
  className = '',
}) {
  const ws = useWorkspace()
  const resolvedJobs = useMemo(() => jobs ?? ws.jobs ?? [], [jobs, ws.jobs])
  const products = ws.products || []

  const [query, setQuery] = useState('')
  const [showTechId, setShowTechId] = useState(false)

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase()
    if (!q) return resolvedJobs
    return resolvedJobs.filter((job) => {
      const name = formatAnalysisRunName(job, products).toLowerCase()
      const dateStr = formatShortDate(job.created_at).toLowerCase()
      const statusStr = String(job.status || '').toLowerCase()
      const idStr = String(job.job_id || '').toLowerCase()
      return (
        name.includes(q) ||
        dateStr.includes(q) ||
        statusStr.includes(q) ||
        idStr.includes(q)
      )
    })
  }, [resolvedJobs, products, query])

  const selectedJob = useMemo(
    () => resolvedJobs.find((j) => j.job_id === value) || null,
    [resolvedJobs, value],
  )

  return (
    <div className={`space-y-1.5 ${className}`}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        {label && (
          <label htmlFor={id} className="block text-xs font-semibold text-[#172923]">
            {label}
          </label>
        )}
        {selectedJob && (
          <button
            type="button"
            onClick={() => setShowTechId((v) => !v)}
            className="inline-flex items-center gap-1 text-[11px] font-medium text-[#64756D] hover:text-[#087A5B]"
          >
            <span>{showTechId ? 'Hide run ID' : 'Technical ID'}</span>
            <ChevronDown className={`size-3 transition-transform ${showTechId ? 'rotate-180' : ''}`} />
          </button>
        )}
      </div>

      {allowSearch && resolvedJobs.length > 3 && (
        <div className="relative">
          <Search className="pointer-events-none absolute left-2.5 top-2 size-3.5 text-[#64756D]" />
          <input
            type="search"
            aria-label="Filter analysis runs by product, method, or date"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Filter by product, method, or date…"
            className="w-full rounded-lg border border-[#DCE8E1] bg-[#F5FAF7] py-1.5 pl-8 pr-3 text-xs text-[#172923] placeholder:text-[#64756D]/70 focus:border-[#087A5B] focus:bg-white focus:outline-none"
          />
        </div>
      )}

      <select
        id={id}
        value={value}
        onChange={(e) => onChange?.(e.target.value)}
        className="w-full rounded-lg border border-[#cadbd2] bg-white px-3 py-2 text-sm text-[#172923] focus:border-[#087A5B] focus:outline-none focus:ring-2 focus:ring-[#087A5B]/20"
      >
        <option value="">{emptyLabel}</option>
        {filtered.map((job) => {
          const title = formatAnalysisRunName(job, products)
          const sub = formatRunSubtitle(job)
          return (
            <option key={job.job_id} value={job.job_id}>
              {sub ? `${title} (${sub})` : title}
            </option>
          )
        })}
      </select>

      {selectedJob && (
        <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-[#64756D]">
          <span>{formatRunSubtitle(selectedJob)}</span>
          {showTechId && (
            <span className="font-mono text-[10px] text-[#64756D] break-all">
              Run ID: {selectedJob.job_id}
            </span>
          )}
        </div>
      )}
    </div>
  )
}

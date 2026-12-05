import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Activity, ArrowRight, Bot, ChevronDown, ChevronRight, Database, MapPin, PackagePlus, Search } from 'lucide-react'
import { extractErrorMessage } from '../api/client'
import { getPipelineStatus, getProduct } from '../api/endpoints'
import { Card, EmptyState, ErrorBanner } from '../components/common/Card'
import { StatusBadge } from '../components/common/StatusBadge'
import { PIPELINE_AGENTS } from '../constants/agents'
import { useOptionalAuth } from '../context/AuthContext'
import { useWorkspace } from '../context/WorkspaceContext'
import { formatAnalysisRunName, formatRunSubtitle } from '../utils/formatters'

export function DashboardPage() {
  const navigate = useNavigate()
  const auth = useOptionalAuth()
  const { products = [], jobs = [], serviceHealth, registerProduct, registerJob, addToast } = useWorkspace()
  const [lookupId, setLookupId] = useState('')
  const [lookupType, setLookupType] = useState('job')
  const [lookupError, setLookupError] = useState(null)
  const [lookupLoading, setLookupLoading] = useState(false)
  const [runSearch, setRunSearch] = useState('')
  const [showTechnicalLookup, setShowTechnicalLookup] = useState(false)

  const normalizedRunSearch = runSearch.trim().toLowerCase()
  const filteredJobs = normalizedRunSearch
    ? jobs.filter((job) => {
        const displayName = formatAnalysisRunName(job, products).toLowerCase()
        const subtitle = formatRunSubtitle(job).toLowerCase()
        const rawId = String(job.job_id || '').toLowerCase()
        return (
          displayName.includes(normalizedRunSearch) ||
          subtitle.includes(normalizedRunSearch) ||
          rawId.includes(normalizedRunSearch)
        )
      })
    : jobs

  const handleLookup = async (e) => {
    e.preventDefault()
    const trimmed = lookupId.trim()
    if (!trimmed) {
      setLookupError('Enter a valid UUID to load from the backend.')
      return
    }
    setLookupError(null)
    setLookupLoading(true)
    try {
      if (lookupType === 'job') {
        const job = await getPipelineStatus(trimmed)
        registerJob(job)
        addToast('Pipeline job loaded from backend.', 'success')
        navigate(`/pipeline?jobId=${encodeURIComponent(job.job_id)}`)
      } else {
        const product = await getProduct(trimmed)
        registerProduct(product)
        addToast(`Loaded product "${product.name}".`, 'success')
        setLookupId('')
      }
    } catch (err) {
      setLookupError(extractErrorMessage(err))
    } finally {
      setLookupLoading(false)
    }
  }

  return (
    <div className="space-y-6">
      {/* Hero Overview */}
      <section className="rounded-2xl border border-[#DCE8E1] bg-gradient-to-br from-white via-white to-[#E8F5EF]/60 p-6 shadow-xs">
        <div className="flex flex-col justify-between gap-4 md:flex-row md:items-center">
          <div>
            <span className="inline-flex items-center rounded-full border border-[#B7DFCE] bg-[#E8F5EF] px-2.5 py-0.5 text-xs font-semibold text-[#064B3C]">
              Product Localization &amp; Expansion
            </span>
            <h2 className="mt-2 text-2xl font-bold tracking-tight text-[#07372F]">
              {auth?.user ? `Welcome back, ${auth.user.full_name}` : 'Prodapt Expansion Workspace'}
            </h2>
            <p className="mt-1 max-w-2xl text-sm text-[#64756D]">
              Add your product manually or from documents, confirm its profile, and run a guided expansion analysis.
            </p>
          </div>
          <div className="flex flex-wrap gap-2.5">
            <Link
              to="/products"
              className="inline-flex items-center gap-2 rounded-lg bg-[#087A5B] px-4 py-2.5 text-sm font-semibold text-white shadow-xs hover:bg-[#06634A] focus:outline-none focus:ring-2 focus:ring-[#087A5B]/40"
            >
              <PackagePlus className="size-4" aria-hidden="true" />
              New Product Analysis
            </Link>
            <Link
              to="/expand"
              className="inline-flex items-center gap-2 rounded-lg border border-[#DCE8E1] bg-white px-4 py-2.5 text-sm font-semibold text-[#172923] hover:bg-[#F5FAF7] focus:outline-none focus:ring-2 focus:ring-[#087A5B]/35"
            >
              <Activity className="size-4 text-[#087A5B]" aria-hidden="true" />
              Market Expansion
            </Link>
          </div>
        </div>

        {/* Workspace Summary Counts */}
        <div className="mt-6 grid gap-3 sm:grid-cols-3">
          <div className="rounded-xl border border-[#DCE8E1] bg-white p-4">
            <div className="text-xs font-medium text-[#64756D]">Your Products</div>
            <div className="mt-1 text-2xl font-bold text-[#07372F]">{products.length}</div>
            <div className="mt-0.5 text-[11px] text-[#64756D]">Ready for market analysis</div>
          </div>
          <div className="rounded-xl border border-[#DCE8E1] bg-white p-4">
            <div className="text-xs font-medium text-[#64756D]">Market Analyses</div>
            <div className="mt-1 text-2xl font-bold text-[#07372F]">{jobs.length}</div>
            <div className="mt-0.5 text-[11px] text-[#64756D]">Saved expansion runs</div>
          </div>
          <div className="rounded-xl border border-[#DCE8E1] bg-white p-4">
            <div className="text-xs font-medium text-[#64756D]">Analysis Agents</div>
            <div className="mt-1 text-2xl font-bold text-[#07372F]">{PIPELINE_AGENTS.length}</div>
            <div className="mt-0.5 text-[11px] text-[#64756D]">Coordinated review stages</div>
          </div>
        </div>
      </section>

      <div className="grid gap-6 lg:grid-cols-2">
        {/* Recent Market Analyses */}
        <Card
          title="Recent Market Analyses"
          subtitle="Select any analysis by product name and method"
          action={
            <Link to="/expand" className="text-xs font-semibold text-[#087A5B] hover:text-[#064B3C]">
              Run Expansion →
            </Link>
          }
        >
          {jobs.length === 0 ? (
            <EmptyState
              icon={Activity}
              title="No market analyses yet"
              description="Add a product and start a market analysis to see recommendations here."
              action={
                <Link
                  to="/products"
                  className="inline-flex items-center gap-1.5 rounded-lg bg-[#087A5B] px-3.5 py-2 text-xs font-semibold text-white hover:bg-[#06634A]"
                >
                  Add Product
                  <ArrowRight className="size-3.5" />
                </Link>
              }
            />
          ) : (
            <div className="space-y-3">
              {jobs.length > 3 && (
                <div className="relative">
                  <Search className="pointer-events-none absolute left-3 top-1/2 size-3.5 -translate-y-1/2 text-[#64756D]" aria-hidden="true" />
                  <input
                    type="text"
                    value={runSearch}
                    onChange={(e) => setRunSearch(e.target.value)}
                    placeholder="Filter analyses by product, method, or status..."
                    aria-label="Filter recent market analyses"
                    className="w-full rounded-lg border border-[#DCE8E1] bg-[#F8FBF9] py-1.5 pl-8 pr-3 text-xs text-[#172923] placeholder:text-[#64756D] focus:border-[#087A5B] focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#087A5B]/20"
                  />
                </div>
              )}
              {filteredJobs.length === 0 ? (
                <div className="rounded-lg border border-dashed border-[#DCE8E1] p-4 text-center text-xs text-[#64756D]">
                  No analyses match "{runSearch}".
                </div>
              ) : (
                <div className="divide-y divide-slate-100">
                  {filteredJobs.slice(0, 6).map((job) => {
                    const displayName = formatAnalysisRunName(job, products)
                    const subtitle = formatRunSubtitle(job)
                    return (
                      <div key={job.job_id} className="flex items-center justify-between gap-3 py-3 first:pt-0 last:pb-0">
                        <div className="min-w-0">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="truncate text-sm font-semibold text-[#07372F]">
                              {displayName}
                            </span>
                            <StatusBadge value={job.status} />
                          </div>
                          <div className="mt-0.5 text-xs text-[#64756D]">
                            {subtitle}
                          </div>
                        </div>
                        <div className="flex shrink-0 items-center gap-1.5">
                          <Link
                            to={`/expand?jobId=${encodeURIComponent(job.job_id)}`}
                            className="rounded-md border border-[#B7DFCE] bg-[#E8F5EF] px-2.5 py-1.5 text-xs font-medium text-[#064B3C] hover:bg-[#d8efe4]"
                          >
                            Results
                          </Link>
                          <Link
                            to={`/pipeline?jobId=${encodeURIComponent(job.job_id)}`}
                            className="rounded-md border border-slate-200 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                          >
                            Stages
                          </Link>
                        </div>
                      </div>
                    )
                  })}
                </div>
              )}
            </div>
          )}
        </Card>

        {/* Recent Products */}
        <Card
          title="Registered Products"
          subtitle="Product profiles ready for regional evaluation"
          action={
            <Link to="/products" className="text-xs font-semibold text-[#087A5B] hover:text-[#064B3C]">
              Add New →
            </Link>
          }
        >
          {products.length === 0 ? (
            <EmptyState
              icon={PackagePlus}
              title="No products added yet"
              description="Add a physical product, digital product, or concept to explore target markets and localization guidance."
              action={
                <Link
                  to="/products"
                  className="inline-flex items-center gap-1.5 rounded-lg bg-[#087A5B] px-3.5 py-2 text-xs font-semibold text-white hover:bg-[#06634A]"
                >
                  Create Product
                  <ArrowRight className="size-3.5" />
                </Link>
              }
            />
          ) : (
            <div className="divide-y divide-slate-100">
              {products.slice(0, 6).map((prod) => (
                <div key={prod.id} className="flex items-center justify-between gap-3 py-3 first:pt-0 last:pb-0">
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="truncate text-sm font-semibold text-slate-900">
                        {prod.name}
                      </span>
                      <StatusBadge value={prod.product_type} />
                    </div>
                    <div className="mt-0.5 text-xs text-slate-500">
                      {prod.category || 'Uncategorized'} · {prod.currency || 'INR'}
                    </div>
                  </div>
                  <Link
                    to={`/expand?productId=${encodeURIComponent(prod.id)}`}
                    className="shrink-0 rounded-md border border-[#B7DFCE] bg-[#E8F5EF] px-2.5 py-1.5 text-xs font-medium text-[#064B3C] hover:bg-[#d8efe4]"
                  >
                    Analyze Markets
                  </Link>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>

      {/* Optional Technical ID Lookup (Collapsed by Default) */}
      <div className="rounded-xl border border-[#DCE8E1] bg-white px-4 py-3 shadow-xs">
        <button
          type="button"
          onClick={() => setShowTechnicalLookup((prev) => !prev)}
          aria-expanded={showTechnicalLookup}
          className="flex w-full items-center justify-between text-left text-xs font-semibold text-[#64756D] hover:text-[#07372F]"
        >
          <span>Open Saved Record by Technical ID (Optional)</span>
          {showTechnicalLookup ? (
            <ChevronDown className="size-4" aria-hidden="true" />
          ) : (
            <ChevronRight className="size-4" aria-hidden="true" />
          )}
        </button>
        {showTechnicalLookup && (
          <div className="mt-3 border-t border-[#E6EFEA] pt-3">
            <form onSubmit={handleLookup} className="flex flex-col gap-3 sm:flex-row sm:items-center">
              <select
                aria-label="Lookup record type"
                value={lookupType}
                onChange={(e) => setLookupType(e.target.value)}
                className="rounded-lg border border-[#cadbd2] bg-white px-3 py-2 text-sm text-[#172923] focus:border-[#087A5B] focus:outline-none focus:ring-2 focus:ring-[#087A5B]/20"
              >
                <option value="job">Analysis Run ID</option>
                <option value="product">Product ID</option>
              </select>
              <input
                type="text"
                value={lookupId}
                onChange={(e) => setLookupId(e.target.value)}
                placeholder="Paste Technical ID (e.g. 550e8400-e29b-41d4-a716-446655440000)"
                aria-label="Record UUID"
                className="flex-1 rounded-lg border border-[#cadbd2] bg-white px-3 py-2 text-sm text-[#172923] placeholder:text-[#64756D]/70 focus:border-[#087A5B] focus:outline-none focus:ring-2 focus:ring-[#087A5B]/20"
              />
              <button
                type="submit"
                disabled={lookupLoading}
                className="inline-flex items-center justify-center gap-2 rounded-lg border border-[#DCE8E1] bg-[#E8F5EF] px-4 py-2 text-sm font-semibold text-[#064B3C] hover:bg-[#d8efe4] disabled:opacity-60"
              >
                <Search className="size-4" aria-hidden="true" />
                {lookupLoading ? 'Loading…' : 'Load Record'}
              </button>
            </form>
            {lookupError && (
              <div className="mt-3">
                <ErrorBanner message={lookupError} />
              </div>
            )}
          </div>
        )}
      </div>

      {/* Quick Navigation Tiles */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Link
          to="/locations"
          className="group rounded-xl border border-[#DCE8E1] bg-white p-4 shadow-xs transition hover:border-[#087A5B]"
        >
          <div className="flex items-center gap-2.5 text-sm font-semibold text-[#07372F] group-hover:text-[#087A5B]">
            <MapPin className="size-4 text-[#087A5B]" aria-hidden="true" />
            Locations &amp; Map Explorer
          </div>
          <p className="mt-1 text-xs text-[#64756D]">
            Review target state suitability, citations, and regional coordinates.
          </p>
        </Link>
        <Link
          to="/agents"
          className="group rounded-xl border border-[#DCE8E1] bg-white p-4 shadow-xs transition hover:border-[#087A5B]"
        >
          <div className="flex items-center gap-2.5 text-sm font-semibold text-[#07372F] group-hover:text-[#087A5B]">
            <Bot className="size-4 text-[#087A5B]" aria-hidden="true" />
            Detailed Stage Results
          </div>
          <p className="mt-1 text-xs text-[#64756D]">
            Inspect detailed findings, warnings, and review flags across all 10 agents.
          </p>
        </Link>
        <Link
          to="/pipeline"
          className="group rounded-xl border border-[#DCE8E1] bg-white p-4 shadow-xs transition hover:border-[#087A5B]"
        >
          <div className="flex items-center gap-2.5 text-sm font-semibold text-[#07372F] group-hover:text-[#087A5B]">
            <Activity className="size-4 text-[#087A5B]" aria-hidden="true" />
            Re-run &amp; Stage Controls
          </div>
          <p className="mt-1 text-xs text-[#64756D]">
            Re-run specific analysis stages or retry incomplete runs.
          </p>
        </Link>
        <Link
          to="/knowledge"
          className="group rounded-xl border border-[#DCE8E1] bg-white p-4 shadow-xs transition hover:border-[#087A5B]"
        >
          <div className="flex items-center gap-2.5 text-sm font-semibold text-[#07372F] group-hover:text-[#087A5B]">
            <Database className="size-4 text-[#087A5B]" aria-hidden="true" />
            Knowledge Base &amp; Documents
          </div>
          <p className="mt-1 text-xs text-[#64756D]">
            Upload compliance files, market briefs, and case studies to ground analyses.
          </p>
        </Link>
      </div>
    </div>
  )
}

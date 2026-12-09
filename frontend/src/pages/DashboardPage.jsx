import { useMemo, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import {
  Activity,
  ArrowRight,
  BookOpen,
  Bot,
  ChevronDown,
  ChevronRight,
  Compass,
  Database,
  Globe2,
  MapPin,
  MessageSquareText,
  PackagePlus,
  Search,
  Sparkles,
  Target,
} from 'lucide-react'
import { extractErrorMessage } from '../api/client'
import { getPipelineStatus, getProduct } from '../api/endpoints'
import { Card, EmptyState, ErrorBanner } from '../components/common/Card'
import { StatusBadge } from '../components/common/StatusBadge'
import { GlobalMarketAtlas } from '../components/map/GlobalMarketAtlas'
import {
  CinematicReveal,
  HudStaggerGrid,
  HudStaggerItem,
  SpringInteractive,
} from '../components/motion/MotionPrimitives'
import { PIPELINE_AGENTS } from '../constants/agents'
import { useOptionalAuth } from '../context/AuthContext'
import { useWorkspace } from '../context/WorkspaceContext'
import { useAnimatedCounter, useMagneticHover, useSubtleTilt } from '../hooks/useAnimations'
import { formatAnalysisRunName, formatRunSubtitle, isValidCoordinatePair } from '../utils/formatters'

function AnimatedMetricTile({ label, value, caption, icon: Icon }) {
  const animated = useAnimatedCounter(value)
  return (
    <HudStaggerItem enableTilt>
      <div className="hud-panel hud-corners hud-sheen rounded-2xl p-4 card-elevate h-full">
        <div className="flex items-center justify-between gap-2">
          <div className="text-xs font-medium text-[#64756D]">{label}</div>
          {Icon && (
            <span className="flex size-7 items-center justify-center rounded-lg border border-[#B7DFCE]/80 bg-[#E8F5EF] text-[#087A5B]">
              <Icon className="size-3.5" aria-hidden="true" />
            </span>
          )}
        </div>
        <div className="mt-2 text-2xl font-bold tracking-tight text-[#07372F] tabular-nums">
          {animated}
        </div>
        <div className="mt-0.5 text-[11px] text-[#64756D]">{caption}</div>
      </div>
    </HudStaggerItem>
  )
}

export function DashboardPage() {
  const navigate = useNavigate()
  const auth = useOptionalAuth()
  const { products = [], jobs = [], registerProduct, registerJob, addToast } = useWorkspace()
  const [lookupId, setLookupId] = useState('')
  const [lookupType, setLookupType] = useState('job')
  const [lookupError, setLookupError] = useState(null)
  const [lookupLoading, setLookupLoading] = useState(false)
  const [runSearch, setRunSearch] = useState('')
  const [showTechnicalLookup, setShowTechnicalLookup] = useState(false)
  const [selectedAtlasId, setSelectedAtlasId] = useState(null)
  const primaryMag = useMagneticHover(6)
  const secondaryMag = useMagneticHover(4)
  const strategyATilt = useSubtleTilt(3)
  const strategyBTilt = useSubtleTilt(3)

  const confirmedCount = useMemo(
    () => products.filter((p) => String(p.profile_status || '').toUpperCase() === 'CONFIRMED').length,
    [products],
  )
  const completedCount = useMemo(
    () => jobs.filter((j) => String(j.status || '').toUpperCase() === 'COMPLETED').length,
    [jobs],
  )

  // Extract strictly verified coordinates stored on existing workspace jobs (never invent fake pins)
  const workspaceMarkers = useMemo(() => {
    const out = []
    const seen = new Set()
    for (const job of jobs) {
      const locs = Array.isArray(job?.selected_locations) ? job.selected_locations : []
      for (const loc of locs) {
        if (!loc || !isValidCoordinatePair(loc.latitude, loc.longitude)) continue
        const label = [loc.city, loc.state, loc.country].filter(Boolean).join(', ') || 'Selected Market'
        const key = `${label}|${Number(loc.latitude).toFixed(3)}|${Number(loc.longitude).toFixed(3)}`
        if (seen.has(key)) continue
        seen.add(key)
        out.push({
          id: `ws-${job.job_id}-${out.length}`,
          title: loc.country || loc.state || label,
          city: loc.city || null,
          latitude: Number(loc.latitude),
          longitude: Number(loc.longitude),
          isMandatory: Boolean(loc.is_mandatory),
          jobId: job.job_id,
        })
      }
    }
    return out
  }, [jobs])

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
      {/* Command-Center Hero */}
      <CinematicReveal>
        <section className="hud-panel hud-corners relative overflow-hidden rounded-2xl bg-gradient-to-br from-white/85 via-[#F9FCFA]/75 to-[#E8F5EF]/80 p-6 shadow-xs telemetry-grid">
          <div className="flex flex-col justify-between gap-4 md:flex-row md:items-center">
            <div>
              <span className="inline-flex items-center gap-1.5 rounded-full border border-[#B7DFCE] bg-[#E8F5EF] px-3 py-0.5 text-xs font-semibold text-[#064B3C]">
                <Sparkles className="size-3.5 text-[#087A5B]" aria-hidden="true" />
                Product Localization &amp; Expansion
              </span>
              <h2 className="mt-2.5 text-2xl font-bold tracking-tight text-[#07372F] sm:text-3xl">
                {auth?.user ? `Welcome back, ${auth.user.full_name}` : 'Prodapt Expansion Workspace'}
              </h2>
              <p className="mt-1 max-w-2xl text-sm text-[#64756D]">
                Add your product manually or from documents, confirm its profile, and run a guided 10-agent expansion analysis.
              </p>
            </div>
            <div className="flex flex-wrap gap-2.5">
              <div
                style={primaryMag.style}
                onMouseMove={primaryMag.onMouseMove}
                onMouseLeave={primaryMag.onMouseLeave}
                className="inline-block"
              >
                <SpringInteractive className="inline-block">
                  <Link
                    to="/products"
                    className="btn-primary hud-sheen inline-flex items-center gap-2 px-4 py-2.5 text-sm"
                  >
                    <PackagePlus className="size-4" aria-hidden="true" />
                    New Product Analysis
                  </Link>
                </SpringInteractive>
              </div>
              <div
                style={secondaryMag.style}
                onMouseMove={secondaryMag.onMouseMove}
                onMouseLeave={secondaryMag.onMouseLeave}
                className="inline-block"
              >
                <SpringInteractive className="inline-block">
                  <Link
                    to="/expand"
                    className="btn-secondary inline-flex items-center gap-2 px-4 py-2.5 text-sm"
                  >
                    <Activity className="size-4 text-[#087A5B]" aria-hidden="true" />
                    Market Expansion
                  </Link>
                </SpringInteractive>
              </div>
            </div>
          </div>

          {/* Live Animated Metric Counters */}
          <HudStaggerGrid className="mt-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <AnimatedMetricTile
              label="Your Products"
              value={products.length}
              caption={`${confirmedCount} confirmed profile${confirmedCount === 1 ? '' : 's'}`}
              icon={PackagePlus}
            />
            <AnimatedMetricTile
              label="Market Analyses"
              value={jobs.length}
              caption={`${completedCount} completed run${completedCount === 1 ? '' : 's'}`}
              icon={Activity}
            />
            <AnimatedMetricTile
              label="Analysis Agents"
              value={PIPELINE_AGENTS.length}
              caption="Coordinated review stages"
              icon={Bot}
            />
            <AnimatedMetricTile
              label="Mapped Targets"
              value={workspaceMarkers.length}
              caption="Verified coordinate pins"
              icon={Globe2}
            />
          </HudStaggerGrid>
        </section>
      </CinematicReveal>

      {/* Dual Strategy Spotlight + Global Intelligence Globe */}
      <CinematicReveal delay={0.04} className="grid gap-6 lg:grid-cols-12">
        <div className="min-w-0 space-y-4 lg:col-span-5">
          <div
            style={strategyATilt.style}
            onMouseMove={strategyATilt.onMouseMove}
            onMouseLeave={strategyATilt.onMouseLeave}
            className="hud-panel hud-corners hud-sheen rounded-2xl p-5 card-elevate"
          >
            <div className="flex items-start justify-between gap-3">
              <div>
                <span className="inline-flex items-center gap-1 rounded-full bg-[#E8F5EF] px-2.5 py-0.5 text-[11px] font-semibold text-[#064B3C]">
                  <Compass className="size-3 text-[#087A5B]" aria-hidden="true" />
                  Strategy A
                </span>
                <h3 className="mt-2 text-base font-bold text-[#07372F]">
                  Discover the Best Markets
                </h3>
                <p className="mt-1 text-xs leading-relaxed text-[#64756D]">
                  Let Prodapt research and rank suitable international or regional markets backed by evidence and 7-dimension scoring.
                </p>
              </div>
            </div>
            <div className="mt-4">
              <Link
                to="/expand?strategy=DISCOVER_BEST_MARKETS"
                className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#087A5B] hover:text-[#064B3C]"
              >
                Launch Strategy A
                <ArrowRight className="size-3.5" aria-hidden="true" />
              </Link>
            </div>
          </div>

          <div
            style={strategyBTilt.style}
            onMouseMove={strategyBTilt.onMouseMove}
            onMouseLeave={strategyBTilt.onMouseLeave}
            className="hud-panel hud-corners hud-sheen rounded-2xl p-5 card-elevate"
          >
            <div className="flex items-start justify-between gap-3">
              <div>
                <span className="inline-flex items-center gap-1 rounded-full bg-teal-50 px-2.5 py-0.5 text-[11px] font-semibold text-teal-800">
                  <Target className="size-3 text-teal-700" aria-hidden="true" />
                  Strategy B
                </span>
                <h3 className="mt-2 text-base font-bold text-[#07372F]">
                  Expand Into My Selected Location
                </h3>
                <p className="mt-1 text-xs leading-relaxed text-[#64756D]">
                  Lock your mandatory target country or city and evaluate all 4 commercialization tracks, compliance, and landed costs.
                </p>
              </div>
            </div>
            <div className="mt-4">
              <Link
                to="/expand?strategy=MANDATORY_TARGET_LOCATION"
                className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#087A5B] hover:text-[#064B3C]"
              >
                Launch Strategy B
                <ArrowRight className="size-3.5" aria-hidden="true" />
              </Link>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <SpringInteractive>
              <Link
                to="/playbook"
                className="hud-panel hud-sheen block rounded-xl p-3.5 card-elevate group"
              >
                <div className="flex items-center gap-2 text-xs font-semibold text-[#07372F] group-hover:text-[#087A5B]">
                  <BookOpen className="size-4 text-[#087A5B]" aria-hidden="true" />
                  Playbooks &amp; PDF
                </div>
                <p className="mt-1 text-[11px] text-[#64756D]">View 17-section reports</p>
              </Link>
            </SpringInteractive>
            <SpringInteractive>
              <Link
                to="/copilot"
                className="hud-panel hud-sheen block rounded-xl p-3.5 card-elevate group"
              >
                <div className="flex items-center gap-2 text-xs font-semibold text-[#07372F] group-hover:text-[#087A5B]">
                  <MessageSquareText className="size-4 text-[#087A5B]" aria-hidden="true" />
                  AI Copilot
                </div>
                <p className="mt-1 text-[11px] text-[#64756D]">Ask cited strategy questions</p>
              </Link>
            </SpringInteractive>
          </div>
        </div>

        <div className="min-w-0 lg:col-span-7">
          <GlobalMarketAtlas
            markers={workspaceMarkers}
            selectedId={selectedAtlasId}
            onSelectMarker={(m) => {
              setSelectedAtlasId(m.id)
              if (m.jobId) {
                navigate(`/expand?jobId=${encodeURIComponent(m.jobId)}`)
              }
            }}
            onOpenDetailedMap={() => navigate('/locations')}
            title="Global Market Overview"
            subtitle="Interactive 3D globe (with 2D atlas fallback) synced with verified target locations from your runs."
            heightClass="h-[310px]"
          />
        </div>
      </CinematicReveal>

      {/* Recent Runs & Products */}
      <CinematicReveal delay={0.08} className="grid gap-6 lg:grid-cols-2">
        <Card
          hud
          title="Recent Market Analyses"
          subtitle="Select any analysis by product name and method"
          icon={Activity}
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
                  className="btn-primary inline-flex items-center gap-1.5 px-3.5 py-2 text-xs"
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
                  <Search
                    className="pointer-events-none absolute left-3 top-1/2 size-3.5 -translate-y-1/2 text-[#64756D]"
                    aria-hidden="true"
                  />
                  <input
                    type="text"
                    value={runSearch}
                    onChange={(e) => setRunSearch(e.target.value)}
                    placeholder="Filter analyses by product, method, or status..."
                    aria-label="Filter recent market analyses"
                    className="input-control w-full bg-[#F8FBF9] py-1.5 pl-8 pr-3 text-xs"
                  />
                </div>
              )}
              {filteredJobs.length === 0 ? (
                <div className="rounded-xl border border-dashed border-[#D8E6DF] p-4 text-center text-xs text-[#64756D]">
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
                          <div className="mt-0.5 text-xs text-[#64756D]">{subtitle}</div>
                        </div>
                        <div className="flex shrink-0 items-center gap-1.5">
                          <Link
                            to={`/expand?jobId=${encodeURIComponent(job.job_id)}`}
                            className="rounded-lg border border-[#B7DFCE] bg-[#E8F5EF] px-2.5 py-1.5 text-xs font-medium text-[#064B3C] transition hover:bg-[#d8efe4]"
                          >
                            Results
                          </Link>
                          <Link
                            to={`/pipeline?jobId=${encodeURIComponent(job.job_id)}`}
                            className="rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-medium text-slate-700 transition hover:bg-slate-50"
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

        <Card
          hud
          title="Registered Products"
          subtitle="Product profiles ready for regional evaluation"
          icon={PackagePlus}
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
                  className="btn-primary inline-flex items-center gap-1.5 px-3.5 py-2 text-xs"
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
                    className="shrink-0 rounded-lg border border-[#B7DFCE] bg-[#E8F5EF] px-2.5 py-1.5 text-xs font-medium text-[#064B3C] transition hover:bg-[#d8efe4]"
                  >
                    Analyze Markets
                  </Link>
                </div>
              ))}
            </div>
          )}
        </Card>
      </CinematicReveal>

      {/* Optional Technical ID Lookup (Collapsed by Default) */}
      <div className="hud-panel rounded-2xl px-4 py-3 shadow-xs">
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
          <div className="mt-3 border-t border-[#E6EFEA] pt-3 animate-fade-in">
            <form onSubmit={handleLookup} className="flex flex-col gap-3 sm:flex-row sm:items-center">
              <select
                aria-label="Lookup record type"
                value={lookupType}
                onChange={(e) => setLookupType(e.target.value)}
                className="input-control px-3 py-2 text-sm"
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
                className="input-control flex-1 px-3 py-2 text-sm"
              />
              <button
                type="submit"
                disabled={lookupLoading}
                className="btn-secondary inline-flex items-center justify-center gap-2 border-[#D8E6DF] bg-[#E8F5EF] px-4 py-2 text-sm text-[#064B3C] hover:bg-[#d8efe4] disabled:opacity-60"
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
      <HudStaggerGrid className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <HudStaggerItem enableTilt>
          <Link
            to="/locations"
            className="hud-panel hud-corners hud-sheen group block h-full rounded-2xl p-4 card-elevate"
          >
            <div className="flex items-center gap-2.5 text-sm font-semibold text-[#07372F] group-hover:text-[#087A5B]">
              <MapPin className="size-4 text-[#087A5B]" aria-hidden="true" />
              Locations &amp; Map Explorer
            </div>
            <p className="mt-1 text-xs text-[#64756D]">
              Review target market suitability, citations, and regional coordinates.
            </p>
          </Link>
        </HudStaggerItem>
        <HudStaggerItem enableTilt>
          <Link
            to="/agents"
            className="hud-panel hud-corners hud-sheen group block h-full rounded-2xl p-4 card-elevate"
          >
            <div className="flex items-center gap-2.5 text-sm font-semibold text-[#07372F] group-hover:text-[#087A5B]">
              <Bot className="size-4 text-[#087A5B]" aria-hidden="true" />
              Detailed Stage Results
            </div>
            <p className="mt-1 text-xs text-[#64756D]">
              Inspect detailed findings, warnings, and review flags across all 10 agents.
            </p>
          </Link>
        </HudStaggerItem>
        <HudStaggerItem enableTilt>
          <Link
            to="/pipeline"
            className="hud-panel hud-corners hud-sheen group block h-full rounded-2xl p-4 card-elevate"
          >
            <div className="flex items-center gap-2.5 text-sm font-semibold text-[#07372F] group-hover:text-[#087A5B]">
              <Activity className="size-4 text-[#087A5B]" aria-hidden="true" />
              Re-run &amp; Stage Controls
            </div>
            <p className="mt-1 text-xs text-[#64756D]">
              Re-run specific analysis stages or retry incomplete runs.
            </p>
          </Link>
        </HudStaggerItem>
        <HudStaggerItem enableTilt>
          <Link
            to="/knowledge"
            className="hud-panel hud-corners hud-sheen group block h-full rounded-2xl p-4 card-elevate"
          >
            <div className="flex items-center gap-2.5 text-sm font-semibold text-[#07372F] group-hover:text-[#087A5B]">
              <Database className="size-4 text-[#087A5B]" aria-hidden="true" />
              Knowledge Base &amp; Documents
            </div>
            <p className="mt-1 text-xs text-[#64756D]">
              Upload compliance files, market briefs, and case studies to ground analyses.
            </p>
          </Link>
        </HudStaggerItem>
      </HudStaggerGrid>
    </div>
  )
}

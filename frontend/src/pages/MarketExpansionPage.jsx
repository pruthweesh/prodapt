import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import {
  CheckCircle2,
  Compass,
  Lock,
  MapPin,
  Play,
  RotateCcw,
  Sparkles,
} from 'lucide-react'
import { extractErrorMessage } from '../api/client'
import { retryPipeline, startPipeline } from '../api/endpoints'
import { Card, ErrorBanner, LoadingState } from '../components/common/Card'
import { AnalysisRunSelect } from '../components/common/AnalysisRunSelect'
import { InfoPopover, METRIC_INFO_COPY } from '../components/common/InfoPopover'
import { formatAnalysisRunName, formatRunSubtitle } from '../utils/formatters'
import { StatusBadge } from '../components/common/StatusBadge'
import { AgentWorkflowVisualizer } from '../components/agents/AgentWorkflowVisualizer'
import { StrategyResultsView } from '../components/expansion/StrategyResultsView'
import { InteractiveLocationPicker } from '../components/map/InteractiveLocationPicker'
import { SpringInteractive } from '../components/motion/MotionPrimitives'
import { useWorkspace } from '../context/WorkspaceContext'
import { usePipelinePolling } from '../hooks/usePipelinePolling'

const JOURNEY_STEPS = [
  '1. Confirm Product',
  '2. Choose Strategy',
  '3. Select Locations',
  '4. Market Analysis',
  '5. Business Results',
]

export function MarketExpansionPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const initialProductId = searchParams.get('productId') || ''
  const initialJobId = searchParams.get('jobId') || ''

  const { products = [], jobs = [], registerJob, addToast } = useWorkspace()

  const [selectedProductId, setSelectedProductId] = useState(
    initialProductId || products[0]?.id || '',
  )
  const [strategy, setStrategy] = useState('') // 'DISCOVER_BEST_MARKETS' | 'MANDATORY_TARGET_LOCATION'
  const [locations, setLocations] = useState([])
  const [allowAiDiscovery, setAllowAiDiscovery] = useState(true)
  const [activeJobId, setActiveJobId] = useState(initialJobId || '')

  const [starting, setStarting] = useState(false)
  const [error, setError] = useState(null)

  const selectedProduct = products.find((p) => p.id === selectedProductId) || null

  const { statusData, resultsData, loading, error: pollError, refresh } = usePipelinePolling(
    activeJobId,
    {
      intervalMs: 3000,
      onStatusUpdate: (next) => registerJob(next),
    },
  )

  useEffect(() => {
    if (initialProductId && initialProductId !== selectedProductId) {
      setSelectedProductId(initialProductId)
    }
  }, [initialProductId, selectedProductId])

  useEffect(() => {
    if (initialJobId && initialJobId !== activeJobId) {
      setActiveJobId(initialJobId)
    }
  }, [initialJobId, activeJobId])

  const effectiveStrategy =
    statusData?.expansion_strategy ||
    statusData?.pipeline_metadata?.expansion_strategy ||
    strategy ||
    'DISCOVER_BEST_MARKETS'

  const handleChooseStrategy = (chosen) => {
    setStrategy(chosen)
    setError(null)
    if (chosen === 'MANDATORY_TARGET_LOCATION' && locations.length > 0) {
      setLocations([{ ...locations[0], is_mandatory: true }])
    } else if (chosen === 'DISCOVER_BEST_MARKETS') {
      // Never carry over a mandatory Strategy B target into Strategy A discovery
      setLocations((prev) => prev.filter((l) => !l.is_mandatory))
    }
  }

  const handleRunAnalysis = async () => {
    if (starting) return
    if (!selectedProductId) {
      setError('Please select or register a product before starting market analysis.')
      return
    }
    if (!strategy) {
      setError('Please choose whether to Discover Best Markets or Analyse My Target Location.')
      return
    }
    if (strategy === 'MANDATORY_TARGET_LOCATION' && locations.length === 0) {
      setError('Please select or pin your mandatory target location before running analysis.')
      return
    }

    setError(null)
    setStarting(true)
    try {
      const payloadLocations = locations.map((loc) => ({
        label: loc.label || null,
        country: loc.country || 'India',
        state: loc.state || null,
        district: loc.district || null,
        city: loc.city || null,
        area: loc.area || null,
        postal_code: loc.postal_code || null,
        latitude: loc.latitude ?? null,
        longitude: loc.longitude ?? null,
        is_mandatory: strategy === 'MANDATORY_TARGET_LOCATION' ? true : Boolean(loc.is_mandatory),
        selection_source: loc.selection_source || 'MANUAL',
      }))

      const filteredLocations =
        strategy === 'DISCOVER_BEST_MARKETS'
          ? payloadLocations.filter((loc) => !loc.is_mandatory)
          : payloadLocations
      const primaryLoc = filteredLocations[0] || null
      const created = await startPipeline({
        product_id: selectedProductId,
        expansion_strategy: strategy,
        selected_locations: filteredLocations.length > 0 ? filteredLocations : null,
        target_state: strategy === 'DISCOVER_BEST_MARKETS' ? null : primaryLoc?.state || primaryLoc?.country || null,
        target_city: strategy === 'DISCOVER_BEST_MARKETS' ? null : primaryLoc?.city || null,
        allow_ai_discovery: strategy === 'DISCOVER_BEST_MARKETS' ? allowAiDiscovery : false,
      })
      registerJob(created)
      setActiveJobId(created.job_id)
      setSearchParams({ productId: selectedProductId, jobId: created.job_id })
      addToast('Market expansion analysis started.', 'success')
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setStarting(false)
    }
  }

  const handleRetry = async () => {
    if (!activeJobId) return
    setError(null)
    try {
      await retryPipeline(activeJobId, { force: false })
      addToast('Retrying analysis…', 'info')
      await refresh()
    } catch (err) {
      setError(extractErrorMessage(err))
    }
  }

  const completedCount = (statusData?.pipeline_metadata?.completed_agents || []).length
  const currentStepIdx = !selectedProductId
    ? 0
    : !strategy
      ? 1
      : !activeJobId
        ? 2
        : statusData?.status === 'COMPLETED'
          ? 4
          : 3

  return (
    <div className="space-y-6">
      {/* Guided Progress Bar */}
      <Card
        hud
        title="Guided Market Expansion"
        subtitle="Answer where to expand or how to adapt your product for a chosen launch market"
        action={
          jobs.length > 0 && (
            <select
              aria-label="Load previous analysis"
              value={activeJobId}
              onChange={(e) => setActiveJobId(e.target.value)}
              className="max-w-full rounded-lg border border-[#cadbd2] bg-white px-2.5 py-1.5 text-xs text-[#172923] focus:border-[#087A5B] focus:outline-none"
            >
              <option value="">New Expansion Analysis</option>
              {jobs.map((j) => {
                const label = formatAnalysisRunName(j, products)
                const sub = formatRunSubtitle(j)
                return (
                  <option key={j.job_id} value={j.job_id}>
                    {sub ? `${label} · ${sub}` : label}
                  </option>
                )
              })}
            </select>
          )
        }
      >
        <ol className="grid gap-2 sm:grid-cols-5">
          {JOURNEY_STEPS.map((label, idx) => {
            const done = idx < currentStepIdx
            const active = idx === currentStepIdx
            return (
              <li
                key={label}
                className={`flex items-center gap-2 rounded-lg border px-3 py-2 text-xs font-medium ${
                  active
                    ? 'border-[#087A5B] bg-[#E8F5EF] text-[#064B3C]'
                    : done
                      ? 'border-emerald-200 bg-emerald-50/70 text-emerald-800'
                      : 'border-[#DCE8E1] bg-[#F5FAF7] text-[#64756D]'
                }`}
              >
                {done ? <CheckCircle2 className="size-3.5 shrink-0 text-emerald-600" /> : null}
                <span className="truncate">{label}</span>
              </li>
            )
          })}
        </ol>
      </Card>

      {/* Step 1: Product Selection & Profile Confirmation Status */}
      <Card
        hud
        title="Step 1 — Select Product Profile"
        subtitle="Use a confirmed product profile for higher accuracy across market and localization checks"
      >
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="min-w-[260px] flex-1">
            <label htmlFor="expand-product-select" className="block text-xs font-semibold text-slate-700">
              Active Product
            </label>
            <select
              id="expand-product-select"
              value={selectedProductId}
              onChange={(e) => setSelectedProductId(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              <option value="">— Select a saved product —</option>
              {products.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} ({p.category || p.product_type})
                </option>
              ))}
            </select>
          </div>

          {selectedProduct && (
            <div className="flex flex-wrap items-center gap-3 text-xs">
              <StatusBadge value={selectedProduct.profile_status || 'DRAFT'} />
              <Link
                to="/products"
                className="font-semibold text-[#087A5B] hover:underline"
              >
                Review / Edit Product Profile
              </Link>
            </div>
          )}

          {products.length === 0 && (
            <Link
              to="/products"
              className="inline-flex items-center gap-1.5 rounded-lg bg-[#087A5B] px-3.5 py-2 text-xs font-semibold text-white hover:bg-[#06634A]"
            >
              Create Product First
            </Link>
          )}
        </div>
      </Card>

      {/* Step 2: Two Clear Expansion Strategy Cards */}
      <div className="grid gap-4 md:grid-cols-2" data-testid="strategy-choice-cards">
        <div
          className={`flex flex-col justify-between rounded-2xl border p-6 transition-all ${
            strategy === 'DISCOVER_BEST_MARKETS'
              ? 'border-[#087A5B] bg-[#E8F5EF]/50 ring-2 ring-[#087A5B]/20'
              : 'border-[#DCE8E1] bg-white hover:border-[#087A5B]/50'
          }`}
        >
          <div>
            <div className="flex items-center justify-between">
              <span className="inline-flex items-center gap-1.5 rounded-full bg-[#E8F5EF] px-2.5 py-1 text-[11px] font-semibold text-[#064B3C]">
                <Compass className="size-3.5 text-[#087A5B]" />
                Strategy A
              </span>
              {strategy === 'DISCOVER_BEST_MARKETS' && <StatusBadge value="Selected" />}
            </div>
            <h3 className="mt-3 text-base font-bold text-[#07372F]">Discover the Best Markets</h3>
            <p className="mt-2 text-xs leading-relaxed text-[#64756D]">
              Find the most promising markets for your product. Prodapt analyses demand indicators,
              regional preferences, competition and market suitability to recommend where you should expand.
            </p>
          </div>
          <button
            type="button"
            onClick={() => handleChooseStrategy('DISCOVER_BEST_MARKETS')}
            className={`mt-5 inline-flex items-center justify-center gap-2 rounded-lg px-4 py-2.5 text-xs font-semibold transition-colors ${
              strategy === 'DISCOVER_BEST_MARKETS'
                ? 'bg-[#087A5B] text-white'
                : 'border border-[#B7DFCE] bg-white text-[#064B3C] hover:bg-[#E8F5EF]'
            }`}
          >
            <Sparkles className="size-4" />
            Discover Best Markets
          </button>
        </div>

        <div
          className={`flex flex-col justify-between rounded-2xl border p-6 transition-all ${
            strategy === 'MANDATORY_TARGET_LOCATION'
              ? 'border-[#087A5B] bg-[#E8F5EF]/50 ring-2 ring-[#087A5B]/20'
              : 'border-[#DCE8E1] bg-white hover:border-[#087A5B]/50'
          }`}
        >
          <div>
            <div className="flex items-center justify-between">
              <span className="inline-flex items-center gap-1.5 rounded-full bg-teal-50 px-2.5 py-1 text-[11px] font-semibold text-[#0B8068]">
                <Lock className="size-3.5" />
                Strategy B
              </span>
              {strategy === 'MANDATORY_TARGET_LOCATION' && <StatusBadge value="Selected" />}
            </div>
            <h3 className="mt-3 text-base font-bold text-[#07372F]">
              Expand Into My Selected Location
            </h3>
            <p className="mt-2 text-xs leading-relaxed text-[#64756D]">
              I already know where I want to launch. Analyse that location and recommend the
              product modifications needed to improve my chances of success.
            </p>
          </div>
          <button
            type="button"
            onClick={() => handleChooseStrategy('MANDATORY_TARGET_LOCATION')}
            className={`mt-5 inline-flex items-center justify-center gap-2 rounded-lg px-4 py-2.5 text-xs font-semibold transition-colors ${
              strategy === 'MANDATORY_TARGET_LOCATION'
                ? 'bg-[#087A5B] text-white'
                : 'border border-[#DCE8E1] bg-white text-[#172923] hover:bg-[#F5FAF7]'
            }`}
          >
            <MapPin className="size-4" />
            Analyse My Target Location
          </button>
        </div>
      </div>

      {/* Step 3: Interactive Location Selection */}
      {strategy && (
        <Card
          hud
          title={
            strategy === 'DISCOVER_BEST_MARKETS'
              ? 'Step 3 — Preferred Expansion Regions (Optional)'
              : 'Step 3 — Select Mandatory Launch Location'
          }
          subtitle={
            strategy === 'DISCOVER_BEST_MARKETS'
              ? 'Search, click the interactive map, or enter preferred states/cities to evaluate.'
              : 'Select or pin the exact location where you plan to launch. Prodapt will never replace it.'
          }
        >
          <InteractiveLocationPicker
            strategy={strategy}
            locations={locations}
            onChange={setLocations}
          />

          {strategy === 'DISCOVER_BEST_MARKETS' && (
            <label className="mt-4 flex items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-xs text-slate-700">
              <input
                type="checkbox"
                checked={allowAiDiscovery}
                onChange={(e) => setAllowAiDiscovery(e.target.checked)}
                className="rounded border-[#cadbd2] text-[#087A5B] focus:ring-[#087A5B]"
              />
              <span className="font-medium">
                Allow Prodapt to discover additional promising markets beyond my preferred list
              </span>
              <InfoPopover {...METRIC_INFO_COPY.aiDiscoveredLocation} />
            </label>
          )}

          {(error || pollError) && (
            <div className="mt-4">
              <ErrorBanner message={error || pollError} />
            </div>
          )}

          <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t border-[#DCE8E1] pt-4">
            <span className="text-xs text-[#64756D]">
              {strategy === 'DISCOVER_BEST_MARKETS'
                ? 'Ranks supported markets strictly using available evidence without fabricating demand.'
                : 'Generates localized taste, packaging, pricing, marketing, and compliance guidance.'}
            </span>
            <SpringInteractive>
              <button
                type="button"
                disabled={starting || !selectedProductId}
                onClick={handleRunAnalysis}
                className="btn-primary hud-sheen inline-flex items-center gap-2 rounded-lg px-5 py-2.5 text-sm font-semibold text-white shadow-sm disabled:opacity-60"
              >
                <Play className="size-4" />
                {starting
                  ? 'Starting Analysis…'
                  : strategy === 'DISCOVER_BEST_MARKETS'
                    ? 'Run Market Discovery'
                    : 'Run Target Location Analysis'}
              </button>
            </SpringInteractive>
          </div>
        </Card>
      )}

      {/* Step 4: Live Analysis Status */}
      {activeJobId && (
        <Card
          hud
          title={formatAnalysisRunName(statusData || jobs.find((j) => j.job_id === activeJobId) || { job_id: activeJobId, product_id: selectedProductId, expansion_strategy: effectiveStrategy }, products)}
          subtitle={statusData ? formatRunSubtitle(statusData) : `Analysis run progress`}
          action={statusData && <StatusBadge value={statusData.status} />}
        >
          {loading && !statusData ? (
            <LoadingState label="Checking analysis status…" />
          ) : statusData ? (
            <div className="space-y-3 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-slate-600">
                  Progress: <span className="font-semibold text-slate-900">{completedCount} / 10</span> analysis stages completed
                </span>
                {statusData.status === 'FAILED' && (
                  <button
                    type="button"
                    onClick={handleRetry}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-amber-300 bg-amber-50 px-3 py-1.5 font-semibold text-amber-800 hover:bg-amber-100"
                  >
                    <RotateCcw className="size-3.5" />
                    Retry Analysis
                  </button>
                )}
              </div>
              <div className="h-2 w-full overflow-hidden rounded-full bg-slate-200">
                <div
                  className={`h-full transition-all duration-300 ${
                    statusData.status === 'FAILED' ? 'bg-rose-500' : 'bg-[#087A5B]'
                  }`}
                  style={{ width: `${Math.max(8, completedCount * 10)}%` }}
                />
              </div>
              <AgentWorkflowVisualizer
                agentStatuses={Object.fromEntries([
                  ...(statusData?.pipeline_metadata?.completed_agents || []).map((a) => [a, 'COMPLETED']),
                  ...(statusData?.pipeline_metadata?.failed_agents || []).map((a) => [a, 'FAILED']),
                  ...(statusData?.pipeline_metadata?.skipped_agents || []).map((a) => [a, 'SKIPPED']),
                ])}
                currentStage={statusData?.current_stage || null}
              />
              {statusData.error_message && <ErrorBanner message={statusData.error_message} />}
            </div>
          ) : null}
        </Card>
      )}

      {/* Step 5: Strategy-Specific Business Results */}
      {resultsData?.agents?.length > 0 && (
        <StrategyResultsView
          jobId={activeJobId}
          product={selectedProduct}
          strategy={effectiveStrategy}
          resultsData={resultsData}
        />
      )}
    </div>
  )
}

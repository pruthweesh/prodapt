import { useEffect, useMemo, useState } from 'react'
import { Compass, MapPin } from 'lucide-react'
import { extractErrorMessage } from '../api/client'
import {
  getPipelineResults,
  runGeoIntelligence,
  runLocationRecommender,
} from '../api/endpoints'
import { Card, EmptyState, ErrorBanner, LoadingState } from '../components/common/Card'
import { AnalysisRunSelect } from '../components/common/AnalysisRunSelect'
import { StatusBadge } from '../components/common/StatusBadge'
import { MarketComparisonBarChart } from '../components/charts/MarketAnalyticsCharts'
import { GeoIntelligenceMap } from '../components/map/GeoIntelligenceMap'
import { GlobalMarketAtlas } from '../components/map/GlobalMarketAtlas'
import { APPROVED_MVP_STATES } from '../constants/agents'
import { useWorkspace } from '../context/WorkspaceContext'
import { extractVerifiedMapMarkers, formatScore } from '../utils/formatters'
import { validateCoordinateInputs } from '../utils/validation'

export function LocationsPage() {
  const { jobs, products, addToast } = useWorkspace()

  const [selectedJobId, setSelectedJobId] = useState(jobs[0]?.job_id || '')
  const [selectedProductId, setSelectedProductId] = useState(products[0]?.id || '')
  const [targetState, setTargetState] = useState(APPROVED_MVP_STATES[0])
  const [targetCity, setTargetCity] = useState('')
  const [latitude, setLatitude] = useState('')
  const [longitude, setLongitude] = useState('')

  const [locationOutput, setLocationOutput] = useState(null)
  const [geoOutput, setGeoOutput] = useState(null)
  const [selectedLocationIndex, setSelectedLocationIndex] = useState(0)

  const [loadingJobResults, setLoadingJobResults] = useState(false)
  const [runningDirect, setRunningDirect] = useState(false)
  const [error, setError] = useState(null)

  useEffect(() => {
    if (!selectedJobId) return
    let active = true
    setLoadingJobResults(true)
    setError(null)

    getPipelineResults(selectedJobId)
      .then((res) => {
        if (!active) return
        const locRow = res.agents?.find((a) => a.agent_name === 'location_recommender')
        const geoRow = res.agents?.find((a) => a.agent_name === 'geo_intelligence')
        if (locRow?.output_data) setLocationOutput(locRow.output_data)
        if (geoRow?.output_data) setGeoOutput(geoRow.output_data)
      })
      .catch((err) => {
        if (active) setError(extractErrorMessage(err))
      })
      .finally(() => {
        if (active) setLoadingJobResults(false)
      })

    return () => {
      active = false
    }
  }, [selectedJobId])

  const handleRunInteractive = async (e) => {
    e.preventDefault()
    if (!selectedProductId) {
      setError('Select or register a product before running location & geo analysis.')
      return
    }
    const coordCheck = validateCoordinateInputs(latitude, longitude)
    if (!coordCheck.valid) {
      setError(coordCheck.error)
      return
    }

    setError(null)
    setRunningDirect(true)
    try {
      const [locRes, geoRes] = await Promise.all([
        runLocationRecommender({
          product_id: selectedProductId,
          persist_output: false,
        }),
        runGeoIntelligence({
          product_id: selectedProductId,
          state: targetState,
          city: targetCity.trim() || null,
          latitude: coordCheck.latitude,
          longitude: coordCheck.longitude,
          persist_output: false,
        }),
      ])
      setLocationOutput(locRes)
      setGeoOutput(geoRes)
      setSelectedLocationIndex(0)
      addToast('Location & Geo-Intelligence analysis completed.', 'success')
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setRunningDirect(false)
    }
  }

  const recommendations = Array.isArray(locationOutput?.recommendations)
    ? locationOutput.recommendations
    : []
  const activeRec = recommendations[selectedLocationIndex] || null

  const mapMarkers = useMemo(
    () => extractVerifiedMapMarkers({ geoOutput, locationOutput }),
    [geoOutput, locationOutput],
  )

  return (
    <div className="space-y-6">
      {/* Controls */}
      <Card
        title="Location Recommendations & Geo-Intelligence"
        subtitle="Load outputs from a pipeline job or run interactive analysis with optional verified coordinates"
      >
        <div className="grid gap-6 lg:grid-cols-2">
          <div>
            <AnalysisRunSelect
              id="loc-job-select"
              label="Load from Analysis Run"
              value={selectedJobId}
              onChange={setSelectedJobId}
              emptyLabel="— Select a saved analysis run —"
            />
          </div>

          <form onSubmit={handleRunInteractive} className="space-y-3">
            <div className="grid gap-2 sm:grid-cols-2">
              <div>
                <label htmlFor="loc-product-select" className="block text-xs font-semibold text-slate-700">
                  Product
                </label>
                <select
                  id="loc-product-select"
                  value={selectedProductId}
                  onChange={(e) => setSelectedProductId(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                >
                  <option value="">— Select product —</option>
                  {products.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label htmlFor="loc-state-select" className="block text-xs font-semibold text-slate-700">
                  Target State (Geo-Intelligence)
                </label>
                <select
                  id="loc-state-select"
                  value={targetState}
                  onChange={(e) => setTargetState(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                >
                  {APPROVED_MVP_STATES.map((st) => (
                    <option key={st} value={st}>
                      {st}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="grid gap-2 sm:grid-cols-3">
              <input
                type="text"
                value={targetCity}
                onChange={(e) => setTargetCity(e.target.value)}
                placeholder="City (optional)"
                aria-label="Target city"
                className="rounded-lg border border-slate-300 px-3 py-2 text-xs"
              />
              <input
                type="number"
                step="any"
                value={latitude}
                onChange={(e) => setLatitude(e.target.value)}
                placeholder="Latitude (e.g. 12.9716)"
                aria-label="Latitude"
                className="rounded-lg border border-slate-300 px-3 py-2 text-xs"
              />
              <input
                type="number"
                step="any"
                value={longitude}
                onChange={(e) => setLongitude(e.target.value)}
                placeholder="Longitude (e.g. 77.5946)"
                aria-label="Longitude"
                className="rounded-lg border border-slate-300 px-3 py-2 text-xs"
              />
            </div>

            <button
              type="submit"
              disabled={runningDirect}
              className="inline-flex items-center gap-2 rounded-lg bg-[#087A5B] px-4 py-2 text-xs font-semibold text-white hover:bg-[#06634A] disabled:opacity-60"
            >
              <Compass className="size-3.5" aria-hidden="true" />
              {runningDirect ? 'Analyzing Locations…' : 'Run Location & Geo Analysis'}
            </button>
          </form>
        </div>

        {error && (
          <div className="mt-4">
            <ErrorBanner message={error} />
          </div>
        )}
      </Card>

      {/* Geographic Map Visualization */}
      <Card
        title="Geographic Map Visualization"
        subtitle="3D Global Atlas alongside detailed verified coordinates for target regions"
      >
        <div className="space-y-4">
          <GlobalMarketAtlas
            markers={mapMarkers}
            selectedId={mapMarkers[selectedLocationIndex]?.id || null}
            onSelectMarker={(m) => {
              const idx = recommendations.findIndex((r) => r.location === m.title)
              if (idx >= 0) setSelectedLocationIndex(idx)
            }}
            title="Global Location Explorer"
            heightClass="h-[260px]"
          />
          <GeoIntelligenceMap markers={mapMarkers} loading={loadingJobResults || runningDirect} />
        </div>
      </Card>

      {recommendations.length > 0 && (
        <MarketComparisonBarChart recommendations={recommendations} />
      )}

      {/* Location Recommendations */}
      <Card
        title="Recommended Expansion Locations"
        subtitle="Scores, criteria breakdown, evidence coverage, and citations"
      >
        {loadingJobResults ? (
          <LoadingState label="Loading location recommendations…" />
        ) : recommendations.length === 0 ? (
          <EmptyState
            icon={MapPin}
            title="No location recommendations loaded"
            description="Select a completed pipeline job or run Location & Geo Analysis above."
          />
        ) : (
          <div className="grid gap-6 lg:grid-cols-3">
            <div className="space-y-2.5">
              {recommendations.map((rec, idx) => (
                <button
                  key={`${rec.location}-${rec.rank}`}
                  type="button"
                  onClick={() => setSelectedLocationIndex(idx)}
                  className={`w-full rounded-xl border p-4 text-left transition ${
                    selectedLocationIndex === idx
                      ? 'border-[#087A5B] bg-[#E8F5EF]/70'
                      : 'border-[#DCE8E1] bg-white hover:bg-[#F5FAF7]'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-sm font-bold text-slate-900">
                      #{rec.rank} {rec.location}
                    </span>
                    <StatusBadge value={rec.confidence} />
                  </div>
                  <div className="mt-2 grid grid-cols-2 gap-2 text-xs text-slate-600">
                    <div>
                      Score: <strong className="text-slate-900">{formatScore(rec.overall_suitability_score)}</strong>
                    </div>
                    <div>
                      Coverage: <strong className="text-slate-900">{formatScore(rec.evidence_coverage)}</strong>
                    </div>
                  </div>
                </button>
              ))}
            </div>

            {activeRec && (
              <div className="space-y-4 rounded-xl border border-slate-200 bg-slate-50/60 p-5 lg:col-span-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h3 className="text-base font-bold text-slate-900">
                      #{activeRec.rank} {activeRec.location} ({activeRec.country || 'India'})
                    </h3>
                    {Array.isArray(activeRec.suggested_cities) && activeRec.suggested_cities.length > 0 && (
                      <p className="text-xs text-slate-500">
                        Suggested Cities: {activeRec.suggested_cities.join(', ')}
                      </p>
                    )}
                  </div>
                  <StatusBadge value={activeRec.confidence} />
                </div>

                {activeRec.why_selected && (
                  <p className="text-xs leading-relaxed text-slate-700">{activeRec.why_selected}</p>
                )}

                {Array.isArray(activeRec.criterion_scores) && activeRec.criterion_scores.length > 0 && (
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead>
                        <tr className="border-b border-slate-200 text-slate-500">
                          <th className="py-2 pr-3 font-semibold">Criterion</th>
                          <th className="py-2 pr-3 font-semibold">Weight</th>
                          <th className="py-2 pr-3 font-semibold">Raw Score</th>
                          <th className="py-2 font-semibold">Status</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-200">
                        {activeRec.criterion_scores.map((cs) => (
                          <tr key={cs.criterion}>
                            <td className="py-2 pr-3 font-medium text-slate-900">
                              {cs.criterion.replace(/_/g, ' ')}
                            </td>
                            <td className="py-2 pr-3 text-slate-600">{formatScore(cs.weight)}</td>
                            <td className="py-2 pr-3 text-slate-900 font-semibold">
                              {cs.available ? formatScore(cs.raw_score) : 'Unavailable'}
                            </td>
                            <td className="py-2">
                              <StatusBadge value={cs.available ? 'COMPLETED' : 'INSUFFICIENT_EVIDENCE'} />
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}

                {Array.isArray(activeRec.missing_evidence) && activeRec.missing_evidence.length > 0 && (
                  <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
                    <div className="font-semibold">Missing Evidence</div>
                    <ul className="mt-1 list-disc pl-4 space-y-0.5">
                      {activeRec.missing_evidence.map((m, i) => (
                        <li key={i}>{m}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            )}
          </div>
        )}
      </Card>
    </div>
  )
}

import { Component, Suspense, lazy, useEffect, useState } from 'react'
import {
  Compass,
  Globe2,
  MapPin,
  Maximize2,
  Pause,
  Play,
  RotateCcw,
  ZoomIn,
  ZoomOut,
} from 'lucide-react'
import { usePrefersReducedMotion } from '../../hooks/useAnimations'
import { isValidCoordinatePair } from '../../utils/formatters'

const LazyGlobalGlobe3D = lazy(() => import('./GlobalGlobe3D'))

function canUseWebGL() {
  if (typeof window === 'undefined' || typeof document === 'undefined') return false
  if (typeof navigator !== 'undefined' && /jsdom/i.test(navigator.userAgent || '')) return false
  try {
    const canvas = document.createElement('canvas')
    return Boolean(
      window.WebGLRenderingContext &&
        (canvas.getContext('webgl') || canvas.getContext('experimental-webgl')),
    )
  } catch {
    return false
  }
}

class GlobeErrorBoundary extends Component {
  constructor(props) {
    super(props)
    this.state = { hasError: false }
  }

  static getDerivedStateFromError() {
    return { hasError: true }
  }

  componentDidCatch() {
    this.props.onError?.()
  }

  render() {
    if (this.state.hasError) return this.props.fallback || null
    return this.props.children
  }
}

// 2D Equirectangular SVG World Silhouette paths (zero external asset URLs, non-India-centric world view)
const WORLD_2D_PATHS = [
  'M 33 88 L 111 72 L 236 55 L 283 84 L 333 128 L 291 160 L 275 186 L 250 172 L 200 183 L 166 205 L 188 230 L 266 230 L 283 227 L 244 205 L 130 147 L 50 100 Z', // N America
  'M 278 225 L 327 225 L 361 247 L 402 269 L 391 302 L 366 330 L 338 358 L 311 402 L 294 380 L 302 336 L 286 286 L 275 263 Z', // S America
  'M 472 152 L 475 133 L 494 130 L 505 111 L 522 100 L 513 83 L 550 58 L 588 58 L 616 70 L 616 125 L 577 138 L 563 150 L 541 147 L 522 130 L 508 133 L 486 152 Z', // Europe
  'M 452 211 L 463 175 L 486 152 L 527 150 L 569 164 L 591 169 L 619 219 L 641 219 L 613 258 L 611 294 L 591 325 L 555 350 L 538 313 L 530 269 L 522 241 L 486 238 Z', // Africa
  'M 588 136 L 616 70 L 694 52 L 791 41 L 888 52 L 977 72 L 950 102 L 891 128 L 861 155 L 838 166 L 800 202 L 788 247 L 772 213 L 750 191 L 716 230 L 688 188 L 655 183 L 633 172 L 600 166 Z', // Asia
  'M 861 166 L 877 158 L 891 147 L 902 130 L 888 136 L 877 152 Z', // Japan
  'M 816 313 L 861 286 L 894 283 L 925 327 L 913 355 L 883 350 L 838 347 L 816 330 Z', // Australia
]

function projectTo2D(lat, lon) {
  return {
    x: ((Number(lon) + 180) / 360) * 1000,
    y: ((90 - Number(lat)) / 180) * 500,
  }
}

function GlobalAtlas2DFallback({
  markers = [],
  originMarker = null,
  selectedId = null,
  onSelectMarker = null,
  hoveredId = null,
  onHoverId = null,
}) {
  const validMarkers = markers.filter((m) => isValidCoordinatePair(m.latitude, m.longitude))
  const originPt =
    originMarker && isValidCoordinatePair(originMarker.latitude, originMarker.longitude)
      ? projectTo2D(originMarker.latitude, originMarker.longitude)
      : null

  return (
    <div className="relative h-full w-full overflow-hidden rounded-xl bg-gradient-to-b from-[#07211b] via-[#0a2c24] to-[#061814]">
      <svg
        viewBox="0 0 1000 500"
        className="h-full w-full"
        role="img"
        aria-label="Global 2D market atlas map"
      >
        {/* Subtle graticule */}
        {[-120, -60, 0, 60, 120].map((lon) => {
          const x = ((lon + 180) / 360) * 1000
          return <line key={lon} x1={x} y1={0} x2={x} y2={500} stroke="rgba(110,231,183,0.10)" strokeWidth="1" />
        })}
        {[-60, -30, 0, 30, 60].map((lat) => {
          const y = ((90 - lat) / 180) * 500
          return <line key={lat} x1={0} y1={y} x2={1000} y2={y} stroke="rgba(110,231,183,0.10)" strokeWidth="1" />
        })}

        {WORLD_2D_PATHS.map((d, idx) => (
          <path
            key={idx}
            d={d}
            fill="rgba(16, 130, 96, 0.48)"
            stroke="rgba(110, 231, 183, 0.4)"
            strokeWidth="1.2"
          />
        ))}

        {/* Connection arcs when real origin or multiple coordinates exist */}
        {validMarkers.map((m, idx) => {
          const p = projectTo2D(m.latitude, m.longitude)
          const start =
            originPt || (validMarkers.length > 1 && idx > 0 ? projectTo2D(validMarkers[0].latitude, validMarkers[0].longitude) : null)
          if (!start) return null
          const mx = (start.x + p.x) / 2
          const my = Math.min(start.y, p.y) - 42
          const isSel = m.id === selectedId
          return (
            <path
              key={`arc-${m.id}`}
              d={`M ${start.x} ${start.y} Q ${mx} ${Math.max(15, my)} ${p.x} ${p.y}`}
              fill="none"
              stroke={isSel ? '#fbbf24' : '#34d399'}
              strokeOpacity={isSel ? 0.9 : 0.45}
              strokeWidth={isSel ? 2 : 1.4}
              className="animate-dash-flow"
            />
          )
        })}

        {originPt && (
          <g>
            <circle cx={originPt.x} cy={originPt.y} r={6} fill="#f59e0b" />
            <circle cx={originPt.x} cy={originPt.y} r={11} fill="none" stroke="#fbbf24" strokeOpacity="0.6" />
          </g>
        )}

        {validMarkers.map((m) => {
          const { x, y } = projectTo2D(m.latitude, m.longitude)
          const isSel = m.id === selectedId || m.id === hoveredId
          const fill = isSel ? '#fbbf24' : m.isMandatory ? '#38bdf8' : '#34d399'
          return (
            <g
              key={m.id}
              onClick={() => onSelectMarker?.(m)}
              onMouseEnter={() => onHoverId?.(m.id)}
              onMouseLeave={() => onHoverId?.(null)}
              className="cursor-pointer"
            >
              <circle cx={x} cy={y} r={isSel ? 13 : 9} fill={fill} fillOpacity="0.22" />
              <circle cx={x} cy={y} r={isSel ? 6 : 4.5} fill={fill} stroke="#06211b" strokeWidth="1.2" />
              {isSel && (
                <text
                  x={Math.min(860, Math.max(12, x + 10))}
                  y={Math.max(20, y - 8)}
                  fill="#ecfdf5"
                  fontSize="12"
                  fontWeight="600"
                >
                  {m.title || m.label}
                </text>
              )}
            </g>
          )
        })}
      </svg>
    </div>
  )
}

export function GlobalMarketAtlas({
  markers = [],
  originMarker = null,
  selectedId = null,
  onSelectMarker = null,
  onOpenDetailedMap = null,
  title = 'Global Market Intelligence Globe',
  subtitle = 'Interactive worldwide geographic overview built from verified run coordinates.',
  emptyMessage = 'No geocoded market coordinates loaded yet. Select locations or run a market expansion analysis to plot verified countries.',
  heightClass = 'h-[340px]',
  testId = 'global-market-atlas',
}) {
  const reducedMotion = usePrefersReducedMotion()
  const [webglSupported, setWebglSupported] = useState(() => canUseWebGL())
  const [viewMode, setViewMode] = useState(() => (canUseWebGL() ? '3d' : '2d'))
  const [autoRotate, setAutoRotate] = useState(() => !reducedMotion)
  const [zoomFactor, setZoomFactor] = useState(1)
  const [resetSignal, setResetSignal] = useState(0)
  const [hoveredId, setHoveredId] = useState(null)
  const [isDark, setIsDark] = useState(
    () => typeof document !== 'undefined' && document.documentElement.dataset.theme === 'dark',
  )

  useEffect(() => {
    if (typeof document === 'undefined' || typeof MutationObserver === 'undefined') return undefined
    const obs = new MutationObserver(() => {
      setIsDark(document.documentElement.dataset.theme === 'dark')
    })
    obs.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] })
    return () => obs.disconnect()
  }, [])

  useEffect(() => {
    if (reducedMotion) setAutoRotate(false)
  }, [reducedMotion])

  const validMarkers = markers.filter((m) => isValidCoordinatePair(m.latitude, m.longitude))
  const activeMarker =
    validMarkers.find((m) => m.id === (hoveredId || selectedId)) || validMarkers[0] || null

  const show3D = viewMode === '3d' && webglSupported

  return (
    <div
      data-testid={testId}
      className="hud-corners overflow-hidden rounded-2xl border border-emerald-400/25 bg-[#071f19] text-white shadow-md"
    >
      {/* Top Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-emerald-400/20 bg-[#072921]/90 px-4 py-3 backdrop-blur-md">
        <div className="min-w-0">
          <div className="flex items-center gap-2">
            <Globe2 className="size-4 text-emerald-300" aria-hidden="true" />
            <h3 className="text-sm font-semibold text-white">{title}</h3>
            <span className="shrink-0 whitespace-nowrap rounded-full border border-emerald-400/30 bg-emerald-400/15 px-2 py-0.5 text-[10px] font-semibold text-emerald-200 tabular-nums">
              {validMarkers.length} pinned
            </span>
          </div>
          {subtitle && <p className="mt-0.5 text-[11px] text-emerald-100/75">{subtitle}</p>}
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          {webglSupported && (
            <div className="inline-flex rounded-lg border border-emerald-400/25 bg-[#051a15] p-0.5 text-[11px]">
              <button
                type="button"
                onClick={() => setViewMode('3d')}
                className={`rounded-md px-2 py-1 font-medium transition ${
                  viewMode === '3d'
                    ? 'bg-emerald-500 text-[#05231b] font-semibold'
                    : 'text-emerald-200 hover:text-white'
                }`}
              >
                3D Globe
              </button>
              <button
                type="button"
                onClick={() => setViewMode('2d')}
                className={`rounded-md px-2 py-1 font-medium transition ${
                  viewMode === '2d'
                    ? 'bg-emerald-500 text-[#05231b] font-semibold'
                    : 'text-emerald-200 hover:text-white'
                }`}
              >
                2D Atlas
              </button>
            </div>
          )}

          {show3D && (
            <>
              <button
                type="button"
                onClick={() => setAutoRotate((prev) => !prev)}
                aria-label={autoRotate ? 'Pause globe rotation' : 'Resume globe rotation'}
                className="rounded-lg border border-emerald-400/25 bg-[#051a15] p-1.5 text-emerald-200 hover:bg-emerald-500/20 hover:text-white"
              >
                {autoRotate ? <Pause className="size-3.5" /> : <Play className="size-3.5" />}
              </button>
              <button
                type="button"
                onClick={() => setZoomFactor((z) => Math.min(1.6, Number((z + 0.15).toFixed(2))))}
                aria-label="Zoom in globe"
                className="rounded-lg border border-emerald-400/25 bg-[#051a15] p-1.5 text-emerald-200 hover:bg-emerald-500/20 hover:text-white"
              >
                <ZoomIn className="size-3.5" />
              </button>
              <button
                type="button"
                onClick={() => setZoomFactor((z) => Math.max(0.75, Number((z - 0.15).toFixed(2))))}
                aria-label="Zoom out globe"
                className="rounded-lg border border-emerald-400/25 bg-[#051a15] p-1.5 text-emerald-200 hover:bg-emerald-500/20 hover:text-white"
              >
                <ZoomOut className="size-3.5" />
              </button>
              <button
                type="button"
                onClick={() => {
                  setZoomFactor(1)
                  setResetSignal((s) => s + 1)
                }}
                aria-label="Reset globe view"
                className="rounded-lg border border-emerald-400/25 bg-[#051a15] p-1.5 text-emerald-200 hover:bg-emerald-500/20 hover:text-white"
              >
                <RotateCcw className="size-3.5" />
              </button>
            </>
          )}

          {onOpenDetailedMap && (
            <button
              type="button"
              onClick={onOpenDetailedMap}
              className="inline-flex items-center gap-1 rounded-lg bg-emerald-500 px-2.5 py-1.5 text-[11px] font-semibold text-[#05231b] transition hover:bg-emerald-400"
            >
              <Maximize2 className="size-3" aria-hidden="true" />
              Detailed Map
            </button>
          )}
        </div>
      </div>

      {/* Viewport */}
      <div className={`relative w-full ${heightClass}`}>
        {/* Micro-telemetry HUD badge */}
        <div className="pointer-events-none absolute left-3 top-3 z-10 hidden sm:flex items-center gap-1.5 rounded-full border border-emerald-400/30 bg-[#051a15]/80 px-2.5 py-1 text-[10px] font-mono tracking-wider text-emerald-200/90 backdrop-blur-md">
          <span className="size-1.5 rounded-full bg-[#00A878]" />
          <span>{show3D ? 'WGS84 // 3D ORBITAL' : 'WGS84 // PLANAR'}</span>
        </div>
        {show3D ? (
          <GlobeErrorBoundary
            onError={() => {
              setWebglSupported(false)
              setViewMode('2d')
            }}
            fallback={
              <GlobalAtlas2DFallback
                markers={validMarkers}
                originMarker={originMarker}
                selectedId={selectedId}
                onSelectMarker={onSelectMarker}
                hoveredId={hoveredId}
                onHoverId={setHoveredId}
              />
            }
          >
            <Suspense
              fallback={
                <div className="flex h-full items-center justify-center text-xs text-emerald-200">
                  Loading 3D global engine…
                </div>
              }
            >
              <LazyGlobalGlobe3D
                markers={validMarkers}
                originMarker={originMarker}
                selectedId={selectedId}
                autoRotate={autoRotate}
                zoomFactor={zoomFactor}
                resetSignal={resetSignal}
                isDark={isDark}
                onSelectMarker={onSelectMarker}
                onWebGLFailure={() => {
                  setWebglSupported(false)
                  setViewMode('2d')
                }}
              />
            </Suspense>
          </GlobeErrorBoundary>
        ) : (
          <GlobalAtlas2DFallback
            markers={validMarkers}
            originMarker={originMarker}
            selectedId={selectedId}
            onSelectMarker={onSelectMarker}
            hoveredId={hoveredId}
            onHoverId={setHoveredId}
          />
        )}

        {/* Empty verified coordinates notice */}
        {validMarkers.length === 0 && (
          <div className="pointer-events-none absolute inset-x-4 bottom-3 flex items-center justify-between gap-2 rounded-xl border border-emerald-400/25 bg-[#051a15]/88 px-3.5 py-2 text-xs text-emerald-100 backdrop-blur-md">
            <span className="flex items-center gap-2">
              <Compass className="size-3.5 shrink-0 text-emerald-300" aria-hidden="true" />
              {emptyMessage}
            </span>
          </div>
        )}
      </div>

      {/* Footer market strip with real pinned locations */}
      {validMarkers.length > 0 && (
        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-emerald-400/20 bg-[#051a15] px-4 py-2.5 text-xs">
          <div className="flex flex-wrap items-center gap-1.5">
            {validMarkers.slice(0, 6).map((m) => {
              const isSelected = m.id === selectedId
              return (
                <button
                  key={m.id}
                  type="button"
                  onClick={() => onSelectMarker?.(m)}
                  className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[11px] font-medium transition ${
                    isSelected
                      ? 'border-amber-400 bg-amber-400/20 text-amber-200'
                      : 'border-emerald-400/25 bg-emerald-500/10 text-emerald-100 hover:border-emerald-300/60'
                  }`}
                >
                  <MapPin className="size-3" aria-hidden="true" />
                  <span>{m.title || m.label}</span>
                  {m.overallScore != null && (
                    <span className="text-[10px] opacity-80 tabular-nums">
                      {Math.round(Number(m.overallScore) * 100)}%
                    </span>
                  )}
                </button>
              )
            })}
          </div>
          {activeMarker && (
            <span className="text-[11px] text-emerald-200/80 tabular-nums">
              {activeMarker.title || activeMarker.label}: {Number(activeMarker.latitude).toFixed(2)},{' '}
              {Number(activeMarker.longitude).toFixed(2)}
            </span>
          )}
        </div>
      )}
    </div>
  )
}

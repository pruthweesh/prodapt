import { useEffect, useMemo, useRef, useState } from 'react'
import mapboxgl from 'mapbox-gl'
import 'mapbox-gl/dist/mapbox-gl.css'
import { AlertTriangle, Compass, MapPin } from 'lucide-react'
import { formatScore, isValidCoordinatePair, sanitizeText } from '../../utils/formatters'
import { StatusBadge } from '../common/StatusBadge'

function buildSafePopupElement(marker) {
  const root = document.createElement('div')
  root.className = 'space-y-1 text-xs text-slate-800 max-w-[220px]'

  const title = document.createElement('div')
  title.className = 'font-semibold text-sm text-slate-900'
  title.textContent = sanitizeText(marker.title, 'Location')
  root.appendChild(title)

  if (marker.suitabilityStatus) {
    const status = document.createElement('div')
    status.className = 'text-[#064B3C] font-medium'
    status.textContent = `Status: ${sanitizeText(marker.suitabilityStatus)}`
    root.appendChild(status)
  }

  const coords = document.createElement('div')
  coords.className = 'font-mono text-[11px] text-slate-500'
  coords.textContent = `${marker.latitude.toFixed(4)}, ${marker.longitude.toFixed(4)}`
  root.appendChild(coords)

  if (marker.overallScore !== null && marker.overallScore !== undefined) {
    const score = document.createElement('div')
    score.textContent = `Score: ${formatScore(marker.overallScore)}`
    root.appendChild(score)
  }

  if (marker.confidence) {
    const conf = document.createElement('div')
    conf.textContent = `Confidence: ${sanitizeText(marker.confidence)}`
    root.appendChild(conf)
  }

  if (marker.whySelected) {
    const why = document.createElement('div')
    why.className = 'text-slate-600 pt-1 border-t border-slate-100'
    why.textContent = sanitizeText(marker.whySelected)
    root.appendChild(why)
  }

  return root
}

export function GeoIntelligenceMap({
  markers = [],
  loading = false,
  error = null,
  accessToken = import.meta.env.VITE_MAPBOX_ACCESS_TOKEN,
}) {
  const containerRef = useRef(null)
  const mapRef = useRef(null)
  const [mapError, setMapError] = useState(null)
  const [selectedId, setSelectedId] = useState(null)

  const token = typeof accessToken === 'string' ? accessToken.trim() : ''
  const validMarkers = useMemo(
    () => markers.filter((m) => isValidCoordinatePair(m.latitude, m.longitude)),
    [markers],
  )

  useEffect(() => {
    if (!token || validMarkers.length === 0 || !containerRef.current) {
      return undefined
    }

    setMapError(null)
    let mapInstance = null
    const mapMarkers = []

    try {
      mapboxgl.accessToken = token
      const first = validMarkers[0]
      mapInstance = new mapboxgl.Map({
        container: containerRef.current,
        style: 'mapbox://styles/mapbox/light-v11',
        center: [first.longitude, first.latitude],
        zoom: validMarkers.length === 1 ? 10 : 5,
      })

      mapInstance.addControl(new mapboxgl.NavigationControl(), 'top-right')
      mapInstance.on('error', (evt) => {
        setMapError(evt?.error?.message || 'Mapbox failed to load map tiles.')
      })

      const bounds = new mapboxgl.LngLatBounds()
      for (const item of validMarkers) {
        const popup = new mapboxgl.Popup({ offset: 20 }).setDOMContent(
          buildSafePopupElement(item),
        )
        const marker = new mapboxgl.Marker({ color: '#087A5B' })
          .setLngLat([item.longitude, item.latitude])
          .setPopup(popup)
          .addTo(mapInstance)

        mapMarkers.push(marker)
        bounds.extend([item.longitude, item.latitude])
      }

      if (validMarkers.length > 1) {
        mapInstance.fitBounds(bounds, { padding: 60, maxZoom: 11 })
      }

      mapRef.current = mapInstance
    } catch (err) {
      setMapError(err?.message || 'Unable to initialize Mapbox map.')
    }

    return () => {
      for (const m of mapMarkers) {
        try {
          m.remove()
        } catch {
          // ignore cleanup errors
        }
      }
      if (mapInstance) {
        try {
          mapInstance.remove()
        } catch {
          // ignore cleanup errors
        }
      }
      mapRef.current = null
    }
  }, [token, validMarkers])

  if (loading) {
    return (
      <div className="flex h-80 items-center justify-center rounded-xl border border-slate-200 bg-slate-50 text-sm text-slate-500">
        Loading geographic intelligence…
      </div>
    )
  }

  if (error) {
    return (
      <div
        role="alert"
        className="flex h-80 flex-col items-center justify-center gap-2 rounded-xl border border-rose-200 bg-rose-50 p-6 text-center text-sm text-rose-800"
      >
        <AlertTriangle className="size-6 text-rose-600" aria-hidden="true" />
        <p className="font-semibold">Geographic Visualization Error</p>
        <p className="max-w-md text-xs text-rose-700">{error}</p>
      </div>
    )
  }

  if (validMarkers.length === 0) {
    return (
      <div
        data-testid="map-no-coordinates"
        className="flex h-80 flex-col items-center justify-center gap-2 rounded-xl border border-dashed border-slate-300 bg-slate-50 p-6 text-center"
      >
        <Compass className="size-7 text-slate-400" aria-hidden="true" />
        <h3 className="text-sm font-semibold text-slate-900">
          Verified Geographic Coordinates Unavailable
        </h3>
        <p className="max-w-md text-xs leading-relaxed text-slate-500">
          No verified latitude/longitude coordinates were returned for this analysis. Prodapt
          does not fabricate map coordinates, heatmaps, or GIS metrics. Supply coordinates in
          the Geo-Intelligence panel to plot verified markers.
        </p>
      </div>
    )
  }

  if (!token) {
    return (
      <div
        data-testid="map-missing-token"
        className="space-y-4 rounded-xl border border-amber-200 bg-amber-50/70 p-5"
      >
        <div className="flex items-start gap-3">
          <AlertTriangle className="mt-0.5 size-5 shrink-0 text-amber-600" aria-hidden="true" />
          <div>
            <h3 className="text-sm font-semibold text-amber-900">
              Mapbox Access Token Not Configured
            </h3>
            <p className="mt-1 text-xs leading-relaxed text-amber-800">
              Set <code className="rounded bg-amber-100 px-1 py-0.5 font-mono">VITE_MAPBOX_ACCESS_TOKEN</code> in{' '}
              <code className="rounded bg-amber-100 px-1 py-0.5 font-mono">frontend/.env.local</code> to enable
              interactive Mapbox rendering. Verified coordinates are still listed below.
            </p>
          </div>
        </div>

        <div className="grid gap-2 sm:grid-cols-2">
          {validMarkers.map((m) => (
            <div
              key={m.id}
              className="rounded-lg border border-amber-200 bg-white p-3 text-xs text-slate-700"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="font-semibold text-slate-900">{m.title}</span>
                {m.suitabilityStatus && <StatusBadge value={m.suitabilityStatus} />}
              </div>
              <div className="mt-1 font-mono text-[11px] text-slate-500">
                Lat: {m.latitude.toFixed(4)}, Lng: {m.longitude.toFixed(4)}
              </div>
            </div>
          ))}
        </div>
      </div>
    )
  }

  return (
    <div className="space-y-3">
      {mapError && (
        <div role="alert" className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800">
          {mapError}
        </div>
      )}
      <div
        ref={containerRef}
        data-testid="mapbox-canvas"
        className="h-80 w-full overflow-hidden rounded-xl border border-slate-200 bg-slate-100 sm:h-96"
      />
      <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
        {validMarkers.map((m) => (
          <button
            key={m.id}
            type="button"
            onClick={() => {
              setSelectedId(m.id)
              if (mapRef.current) {
                mapRef.current.flyTo({ center: [m.longitude, m.latitude], zoom: 11 })
              }
            }}
            className={`flex items-start gap-2.5 rounded-lg border p-3 text-left text-xs transition-colors ${
              selectedId === m.id
                ? 'border-[#087A5B] bg-[#E8F5EF]/70'
                : 'border-[#DCE8E1] bg-white hover:bg-[#F5FAF7]'
            }`}
          >
            <MapPin className="mt-0.5 size-4 shrink-0 text-[#087A5B]" aria-hidden="true" />
            <div className="min-w-0 flex-1">
              <div className="flex items-center justify-between gap-2">
                <span className="truncate font-semibold text-slate-900">{m.title}</span>
                {m.confidence && <StatusBadge value={m.confidence} />}
              </div>
              <div className="mt-0.5 font-mono text-[11px] text-slate-500">
                {m.latitude.toFixed(4)}, {m.longitude.toFixed(4)}
              </div>
              {m.overallScore !== null && m.overallScore !== undefined && (
                <div className="mt-1 text-slate-600">
                  Score: <span className="font-medium">{formatScore(m.overallScore)}</span>
                </div>
              )}
            </div>
          </button>
        ))}
      </div>
    </div>
  )
}

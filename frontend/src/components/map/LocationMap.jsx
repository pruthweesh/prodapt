import { useEffect, useMemo, useRef, useState } from 'react'
import L from 'leaflet'
import markerIcon2x from 'leaflet/dist/images/marker-icon-2x.png'
import markerIcon from 'leaflet/dist/images/marker-icon.png'
import markerShadow from 'leaflet/dist/images/marker-shadow.png'
import { AlertTriangle, Compass, Layers, LocateFixed, MapPin, Trash2 } from 'lucide-react'
import {
  CircleMarker,
  MapContainer,
  Marker,
  Popup,
  TileLayer,
  useMap,
  useMapEvents,
} from 'react-leaflet'
import { isValidCoordinatePair } from '../../utils/formatters'
import { StatusBadge } from '../common/StatusBadge'

export const DEFAULT_INDIA_CENTER = [22.5937, 78.9629]
export const DEFAULT_INDIA_ZOOM = 5
export const DEFAULT_WORLD_CENTER = [20.0, 15.0]
export const DEFAULT_WORLD_ZOOM = 2
export const DEFAULT_OSM_TILE_URL = 'https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png'
export const OSM_ATTRIBUTION =
  '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'

// Ensure standard Leaflet marker assets resolve reliably in Vite production bundles
const DEFAULT_MARKER_ICON = L.icon({
  iconRetinaUrl: markerIcon2x,
  iconUrl: markerIcon,
  shadowUrl: markerShadow,
  iconSize: [25, 41],
  iconAnchor: [12, 41],
  popupAnchor: [1, -34],
  shadowSize: [41, 41],
})

const SELECTED_MARKER_ICON = L.icon({
  iconRetinaUrl: markerIcon2x,
  iconUrl: markerIcon,
  shadowUrl: markerShadow,
  iconSize: [30, 48],
  iconAnchor: [15, 48],
  popupAnchor: [1, -40],
  shadowSize: [46, 46],
  className: 'hue-rotate-[280deg] saturate-150',
})

export function normalizeCoordinate(value) {
  const num = Number(value)
  if (!Number.isFinite(num)) return null
  return Number(num.toFixed(6))
}

function MapClickHandler({ onMapClick, interactive }) {
  useMapEvents({
    click(e) {
      if (!interactive || typeof onMapClick !== 'function') return
      const latitude = normalizeCoordinate(e?.latlng?.lat)
      const longitude = normalizeCoordinate(e?.latlng?.lng)
      if (!isValidCoordinatePair(latitude, longitude)) return
      onMapClick({ latitude, longitude })
    },
  })
  return null
}

function MapViewportController({ focusCoordinates, validLocations, fitTrigger, resetTrigger, worldResetTrigger }) {
  const map = useMap()
  const lastFocusKeyRef = useRef(null)
  const lastFitRef = useRef(0)
  const lastResetRef = useRef(0)
  const lastWorldResetRef = useRef(0)

  useEffect(() => {
    if (!focusCoordinates) return
    const { latitude, longitude, zoom = 10, key } = focusCoordinates
    if (!isValidCoordinatePair(latitude, longitude)) return
    const token = key ?? `${latitude}:${longitude}:${zoom}`
    if (lastFocusKeyRef.current === token) return
    lastFocusKeyRef.current = token
    if (typeof map.flyTo === 'function') {
      map.flyTo([latitude, longitude], zoom, { duration: 0.55 })
    } else if (typeof map.setView === 'function') {
      map.setView([latitude, longitude], zoom)
    }
  }, [focusCoordinates, map])

  useEffect(() => {
    if (!fitTrigger || fitTrigger === lastFitRef.current) return
    lastFitRef.current = fitTrigger
    if (validLocations.length === 0) return
    if (validLocations.length === 1) {
      const only = validLocations[0]
      map.flyTo?.([only.latitude, only.longitude], 10, { duration: 0.5 })
      return
    }
    const bounds = L.latLngBounds(validLocations.map((loc) => [loc.latitude, loc.longitude]))
    if (bounds.isValid() && typeof map.fitBounds === 'function') {
      map.fitBounds(bounds, { padding: [40, 40], maxZoom: 11 })
    }
  }, [fitTrigger, map, validLocations])

  useEffect(() => {
    if (!resetTrigger || resetTrigger === lastResetRef.current) return
    lastResetRef.current = resetTrigger
    map.setView?.(DEFAULT_INDIA_CENTER, DEFAULT_INDIA_ZOOM)
  }, [resetTrigger, map])

  useEffect(() => {
    if (!worldResetTrigger || worldResetTrigger === lastWorldResetRef.current) return
    lastWorldResetRef.current = worldResetTrigger
    map.setView?.(DEFAULT_WORLD_CENTER, DEFAULT_WORLD_ZOOM)
  }, [worldResetTrigger, map])

  return null
}

/**
 * Reusable controlled OpenStreetMap + Leaflet map component.
 * Displays real OSM tiles with visible attribution, supports click-to-select,
 * synchronized multi-marker popups, zoom/pan, fit-bounds, and India default view.
 */
export function LocationMap({
  locations = [],
  selectedLocationId = null,
  focusCoordinates = null,
  onMapClick,
  onMarkerClick,
  onRemoveLocation,
  interactive = true,
  tileUrl = import.meta.env.VITE_MAP_TILE_URL || DEFAULT_OSM_TILE_URL,
  heightClass = 'h-72 sm:h-96',
  testId = 'osm-leaflet-map',
}) {
  const [tileState, setTileState] = useState('loading') // 'loading' | 'ready' | 'error'
  const [fitTrigger, setFitTrigger] = useState(0)
  const [resetTrigger, setResetTrigger] = useState(0)
  const [worldResetTrigger, setWorldResetTrigger] = useState(0)

  const resolvedTileUrl = (typeof tileUrl === 'string' && tileUrl.trim()) || DEFAULT_OSM_TILE_URL

  const { validLocations, invalidCount } = useMemo(() => {
    const valid = []
    let invalid = 0
    for (const item of locations || []) {
      if (!item) continue
      const hasRawCoords =
        (item.latitude !== null && item.latitude !== undefined && item.latitude !== '') ||
        (item.longitude !== null && item.longitude !== undefined && item.longitude !== '')
      if (isValidCoordinatePair(item.latitude, item.longitude)) {
        valid.push({
          ...item,
          latitude: Number(item.latitude),
          longitude: Number(item.longitude),
        })
      } else if (hasRawCoords) {
        invalid += 1
      }
    }
    return { validLocations: valid, invalidCount: invalid }
  }, [locations])

  const tileEventHandlers = useMemo(
    () => ({
      loading() {
        setTileState((prev) => (prev === 'ready' ? 'ready' : 'loading'))
      },
      load() {
        setTileState('ready')
      },
      tileerror() {
        setTileState((prev) => (prev === 'ready' ? prev : 'error'))
      },
    }),
    [],
  )

  return (
    <div className="space-y-2.5" data-testid={testId}>
      {/* Compact Responsive Map Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
        <div className="flex flex-wrap items-center gap-2 text-slate-600">
          <span className="inline-flex items-center gap-1 rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 text-[11px] font-medium text-emerald-800">
            <Layers className="size-3" />
            OpenStreetMap Live
          </span>
          {tileState === 'loading' && (
            <span className="text-[11px] text-slate-500">Loading map tiles…</span>
          )}
          <span className="text-[11px] text-slate-500">
            {validLocations.length} pinned {validLocations.length === 1 ? 'marker' : 'markers'}
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          {validLocations.length > 0 && (
            <button
              type="button"
              onClick={() => setFitTrigger((c) => c + 1)}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-[11px] font-medium text-slate-700 hover:bg-slate-50"
            >
              <LocateFixed className="size-3" />
              {validLocations.length > 1 ? 'Fit All Markers' : 'Center on Marker'}
            </button>
          )}
          <button
            type="button"
            onClick={() => setWorldResetTrigger((c) => c + 1)}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-[11px] font-medium text-slate-700 hover:bg-slate-50"
          >
            <Compass className="size-3" />
            World View
          </button>
          <button
            type="button"
            onClick={() => setResetTrigger((c) => c + 1)}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-[11px] font-medium text-slate-700 hover:bg-slate-50"
          >
            <Compass className="size-3" />
            India View
          </button>
        </div>
      </div>

      {tileState === 'error' && (
        <div
          role="alert"
          className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900"
        >
          <AlertTriangle className="mt-0.5 size-4 shrink-0 text-amber-600" />
          <span>
            OpenStreetMap tiles could not be loaded (network or tile server restriction). You can still click the map
            to record coordinates or enter locations manually below.
          </span>
        </div>
      )}

      {invalidCount > 0 && (
        <div
          role="status"
          className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-1.5 text-[11px] text-amber-800"
        >
          {invalidCount} selected {invalidCount === 1 ? 'entry has' : 'entries have'} invalid or missing coordinates and
          {invalidCount === 1 ? ' is' : ' are'} omitted from the map pin layer.
        </div>
      )}

      {/* Map Canvas Container (isolated z-index prevents overlapping AppShell sticky headers) */}
      <div
        className={`relative isolate z-0 w-full overflow-hidden rounded-xl border border-slate-200 bg-slate-100 ${heightClass}`}
      >
        <MapContainer
          center={validLocations.length > 0 ? [validLocations[0].latitude, validLocations[0].longitude] : DEFAULT_INDIA_CENTER}
          zoom={validLocations.length > 0 ? 5 : DEFAULT_INDIA_ZOOM}
          scrollWheelZoom
          zoomControl
          dragging
          className="h-full w-full"
          style={{ height: '100%', width: '100%' }}
        >
          <TileLayer
            url={resolvedTileUrl}
            attribution={OSM_ATTRIBUTION}
            eventHandlers={tileEventHandlers}
          />

          <MapClickHandler onMapClick={onMapClick} interactive={interactive} />
          <MapViewportController
            focusCoordinates={focusCoordinates}
            validLocations={validLocations}
            fitTrigger={fitTrigger}
            resetTrigger={resetTrigger}
            worldResetTrigger={worldResetTrigger}
          />

          {validLocations.map((loc, idx) => {
            const key = loc.id || `${loc.latitude}-${loc.longitude}-${idx}`
            const isSelected = Boolean(selectedLocationId && loc.id === selectedLocationId)
            const displayName =
              loc.label ||
              [loc.city, loc.district, loc.state, loc.country].filter(Boolean).join(', ') ||
              loc.title ||
              `Pinned Location (${loc.latitude.toFixed(4)}, ${loc.longitude.toFixed(4)})`

            return (
              <span key={key}>
                {(isSelected || loc.is_mandatory) && (
                  <CircleMarker
                    center={[loc.latitude, loc.longitude]}
                    radius={14}
                    pathOptions={{
                      color: loc.is_mandatory ? '#064B3C' : '#087A5B',
                      fillColor: loc.is_mandatory ? '#00A878' : '#0B8068',
                      fillOpacity: 0.22,
                      weight: 2,
                    }}
                  />
                )}
                <Marker
                  position={[loc.latitude, loc.longitude]}
                  icon={isSelected ? SELECTED_MARKER_ICON : DEFAULT_MARKER_ICON}
                  eventHandlers={{
                    click: () => {
                      if (typeof onMarkerClick === 'function') {
                        onMarkerClick(loc)
                      }
                    },
                  }}
                >
                  <Popup>
                    <div className="min-w-[180px] space-y-1.5 text-xs text-slate-800">
                      <div className="flex items-start justify-between gap-2">
                        <span className="font-semibold text-slate-900">{displayName}</span>
                        {loc.is_mandatory ? (
                          <StatusBadge value="Mandatory" />
                        ) : loc.selection_source === 'MAP' ? (
                          <StatusBadge value="Map Pin" />
                        ) : null}
                      </div>
                      <div className="flex items-center gap-1 font-mono text-[11px] text-slate-500">
                        <MapPin className="size-3 shrink-0 text-[#087A5B]" />
                        <span>
                          {loc.latitude.toFixed(6)}, {loc.longitude.toFixed(6)}
                        </span>
                      </div>
                      {loc.overallScore !== null && loc.overallScore !== undefined && (
                        <div className="text-[11px] text-slate-700">
                          Suitability Score: <span className="font-semibold">{(loc.overallScore * 100).toFixed(1)}%</span>
                        </div>
                      )}
                      {loc.whySelected && (
                        <p className="border-t border-slate-100 pt-1 text-[11px] leading-snug text-slate-600">
                          {loc.whySelected}
                        </p>
                      )}
                      {interactive && typeof onRemoveLocation === 'function' && (
                        <button
                          type="button"
                          onClick={() => onRemoveLocation(loc)}
                          className="mt-1 inline-flex items-center gap-1 rounded border border-rose-200 bg-rose-50 px-2 py-0.5 text-[11px] font-medium text-rose-700 hover:bg-rose-100"
                        >
                          <Trash2 className="size-3" />
                          Remove Marker
                        </button>
                      )}
                    </div>
                  </Popup>
                </Marker>
              </span>
            )
          })}
        </MapContainer>
      </div>
    </div>
  )
}

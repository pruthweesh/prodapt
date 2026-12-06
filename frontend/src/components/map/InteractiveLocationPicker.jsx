import { useCallback, useEffect, useRef, useState } from 'react'
import {
  ArrowDown,
  ArrowUp,
  Compass,
  Lock,
  Map as MapIcon,
  Plus,
  Search,
  Trash2,
} from 'lucide-react'
import { reverseGeocodeCoordinates, searchLocations } from '../../api/endpoints'
import { EXPANDED_INDIAN_STATES } from '../../constants/agents'
import { isValidCoordinatePair } from '../../utils/formatters'
import { InfoPopover, METRIC_INFO_COPY } from '../common/InfoPopover'
import { StatusBadge } from '../common/StatusBadge'
import { LocationMap, normalizeCoordinate } from './LocationMap'

function buildDisplayLabel(item) {
  return (
    item.label ||
    [item.area, item.city, item.district, item.state, item.country].filter(Boolean).join(', ') ||
    (isValidCoordinatePair(item.latitude, item.longitude)
      ? `Map Pin (${Number(item.latitude).toFixed(4)}, ${Number(item.longitude).toFixed(4)})`
      : 'Location')
  )
}

function isSameLocation(a, b) {
  if (
    isValidCoordinatePair(a?.latitude, a?.longitude) &&
    isValidCoordinatePair(b?.latitude, b?.longitude)
  ) {
    if (
      Math.abs(Number(a.latitude) - Number(b.latitude)) < 0.0001 &&
      Math.abs(Number(a.longitude) - Number(b.longitude)) < 0.0001 &&
      (a.city || '').toLowerCase() === (b.city || '').toLowerCase() &&
      (a.state || '').toLowerCase() === (b.state || '').toLowerCase()
    ) {
      return true
    }
  }
  const labelA = buildDisplayLabel(a).trim().toLowerCase()
  const labelB = buildDisplayLabel(b).trim().toLowerCase()
  return Boolean(labelA && labelA === labelB)
}

export function InteractiveLocationPicker({
  strategy = 'DISCOVER_BEST_MARKETS',
  locations = [],
  onChange,
  tileUrl,
}) {
  const isMandatoryStrategy = strategy === 'MANDATORY_TARGET_LOCATION'
  const [searchQuery, setSearchQuery] = useState('')
  const [searchResults, setSearchResults] = useState([])
  const [hasSearched, setHasSearched] = useState(false)
  const [searching, setSearching] = useState(false)
  const [searchError, setSearchError] = useState(null)
  const [duplicateNotice, setDuplicateNotice] = useState(null)

  const [manualForm, setManualForm] = useState({
    country: 'India',
    state: 'Karnataka',
    district: '',
    city: '',
    area: '',
    postal_code: '',
  })

  const [mapOpen, setMapOpen] = useState(true)
  const [selectedLocationId, setSelectedLocationId] = useState(null)
  const [focusCoordinates, setFocusCoordinates] = useState(null)
  const [pinLoading, setPinLoading] = useState(false)
  const [pinWarning, setPinWarning] = useState(null)

  const latestLocationsRef = useRef(locations)
  useEffect(() => {
    latestLocationsRef.current = locations
  }, [locations])

  const addLocationItem = useCallback(
    (item) => {
      setDuplicateNotice(null)
      const normalizedLat =
        item.latitude !== null && item.latitude !== undefined && item.latitude !== ''
          ? normalizeCoordinate(item.latitude)
          : null
      const normalizedLon =
        item.longitude !== null && item.longitude !== undefined && item.longitude !== ''
          ? normalizeCoordinate(item.longitude)
          : null

      const candidate = {
        id: item.id || `loc-${Date.now()}-${Math.random().toString(16).slice(2, 7)}`,
        label: '',
        country: item.country || 'India',
        state: item.state || '',
        district: item.district || '',
        city: item.city || '',
        area: item.area || '',
        postal_code: item.postal_code || '',
        latitude: isValidCoordinatePair(normalizedLat, normalizedLon) ? normalizedLat : null,
        longitude: isValidCoordinatePair(normalizedLat, normalizedLon) ? normalizedLon : null,
        is_mandatory: isMandatoryStrategy ? true : Boolean(item.is_mandatory),
        selection_source: item.selection_source || 'MANUAL',
      }
      candidate.label = item.label || buildDisplayLabel(candidate)

      const existingMatch = (latestLocationsRef.current || []).find((loc) =>
        isSameLocation(loc, candidate),
      )
      if (existingMatch && !isMandatoryStrategy) {
        setSelectedLocationId(existingMatch.id)
        if (isValidCoordinatePair(existingMatch.latitude, existingMatch.longitude)) {
          setFocusCoordinates({
            latitude: existingMatch.latitude,
            longitude: existingMatch.longitude,
            zoom: 10,
            key: `dup-${existingMatch.id}-${Date.now()}`,
          })
        }
        setDuplicateNotice(`"${existingMatch.label}" is already in your selected list.`)
        return existingMatch
      }

      if (isMandatoryStrategy) {
        onChange([candidate])
      } else {
        onChange([...(latestLocationsRef.current || []), candidate])
      }
      setSelectedLocationId(candidate.id)
      if (isValidCoordinatePair(candidate.latitude, candidate.longitude)) {
        setFocusCoordinates({
          latitude: candidate.latitude,
          longitude: candidate.longitude,
          zoom: candidate.selection_source === 'MAP' ? 11 : 10,
          key: `add-${candidate.id}`,
        })
      }
      return candidate
    },
    [isMandatoryStrategy, onChange],
  )

  const handleSearch = async (qVal) => {
    setSearchQuery(qVal)
    setSearchError(null)
    if (!qVal.trim()) {
      setSearchResults([])
      setHasSearched(false)
      return
    }
    setSearching(true)
    setHasSearched(true)
    try {
      const res = await searchLocations(qVal.trim(), 8)
      setSearchResults(res?.results || [])
    } catch {
      const low = qVal.trim().toLowerCase()
      const localMatches = EXPANDED_INDIAN_STATES.filter((st) => st.toLowerCase().includes(low)).map(
        (st) => ({
          label: `${st}, India`,
          country: 'India',
          state: st,
          district: null,
          city: null,
          latitude: null,
          longitude: null,
        }),
      )
      setSearchResults(localMatches)
      setSearchError('Live location search was unreachable; showing offline Indian state matches.')
    } finally {
      setSearching(false)
    }
  }

  const handleMapClick = useCallback(
    async ({ latitude, longitude }) => {
      const cleanLat = normalizeCoordinate(latitude)
      const cleanLon = normalizeCoordinate(longitude)
      if (!isValidCoordinatePair(cleanLat, cleanLon)) {
        setPinWarning('Clicked map point produced invalid coordinates.')
        return
      }

      // Immediately add visible marker to existing selected-location state
      const added = addLocationItem({
        label: `Map Pin (${cleanLat.toFixed(4)}, ${cleanLon.toFixed(4)})`,
        country: 'India',
        latitude: cleanLat,
        longitude: cleanLon,
        selection_source: 'MAP',
        is_mandatory: isMandatoryStrategy,
      })

      setPinLoading(true)
      setPinWarning(null)
      try {
        const resolved = await reverseGeocodeCoordinates(cleanLat, cleanLon)
        const updatedList = (latestLocationsRef.current || []).map((loc) => {
          if (loc.id !== added.id) return loc
          return {
            ...loc,
            label: resolved.label || loc.label,
            country: resolved.country || loc.country || 'India',
            state: resolved.state || loc.state || '',
            district: resolved.district || loc.district || '',
            city: resolved.city || loc.city || '',
            postal_code: resolved.postal_code || loc.postal_code || '',
            latitude: resolved.latitude ?? cleanLat,
            longitude: resolved.longitude ?? cleanLon,
          }
        })
        onChange(updatedList)
        if (resolved.warning) {
          setPinWarning(resolved.warning)
        }
      } catch {
        setPinWarning(
          'Reverse geocoding service unavailable; exact coordinates were saved directly.',
        )
      } finally {
        setPinLoading(false)
      }
    },
    [addLocationItem, isMandatoryStrategy, onChange],
  )

  const handleMarkerClick = useCallback((loc) => {
    setSelectedLocationId(loc.id)
    if (isValidCoordinatePair(loc.latitude, loc.longitude)) {
      setFocusCoordinates({
        latitude: loc.latitude,
        longitude: loc.longitude,
        zoom: 11,
        key: `marker-${loc.id}-${Date.now()}`,
      })
    }
  }, [])

  const removeById = useCallback(
    (locOrId) => {
      const targetId = typeof locOrId === 'string' ? locOrId : locOrId?.id
      if (!targetId) return
      onChange((latestLocationsRef.current || []).filter((loc) => loc.id !== targetId))
      setSelectedLocationId((prev) => (prev === targetId ? null : prev))
    },
    [onChange],
  )

  const moveById = (locId, delta) => {
    const index = locations.findIndex((loc) => loc.id === locId)
    const nextIdx = index + delta
    if (index < 0 || nextIdx < 0 || nextIdx >= locations.length) return
    const copy = [...locations]
    const [item] = copy.splice(index, 1)
    copy.splice(nextIdx, 0, item)
    onChange(copy)
  }

  const toggleMandatoryById = (locId) => {
    const copy = locations.map((loc) =>
      loc.id === locId ? { ...loc, is_mandatory: !loc.is_mandatory } : loc,
    )
    onChange(copy)
  }

  const updateFieldById = (locId, field, val) => {
    const copy = locations.map((loc) => {
      if (loc.id !== locId) return loc
      const updated = { ...loc, [field]: val }
      updated.label =
        [updated.area, updated.city, updated.district, updated.state, updated.country]
          .filter(Boolean)
          .join(', ') || updated.label
      return updated
    })
    onChange(copy)
  }

  const handleManualAdd = (e) => {
    e.preventDefault()
    const hasCountry = Boolean(manualForm.country.trim() && manualForm.country.trim().toLowerCase() !== 'india')
    if (!manualForm.state.trim() && !manualForm.city.trim() && !hasCountry) return
    addLocationItem({
      ...manualForm,
      selection_source: isMandatoryStrategy ? 'MANUAL' : 'PREFERRED',
      is_mandatory: isMandatoryStrategy,
    })
    setManualForm((prev) => ({ ...prev, district: '', city: '', area: '', postal_code: '' }))
  }

  return (
    <div className="space-y-5">
      {/* Quick Search & Interactive Map Toggle */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div className="relative flex-1">
          <label htmlFor="loc-quick-search" className="block text-xs font-semibold text-slate-700">
            Search Country, State, City or District
          </label>
          <div className="relative mt-1">
            <Search className="pointer-events-none absolute left-3 top-2.5 size-4 text-slate-400" />
            <input
              id="loc-quick-search"
              type="text"
              value={searchQuery}
              onChange={(e) => handleSearch(e.target.value)}
              placeholder="e.g. Singapore, Tokyo, Paris, Bengaluru, Kochi…"
              className="w-full rounded-lg border border-[#cadbd2] bg-white py-2 pl-9 pr-3 text-sm focus:border-[#087A5B] focus:outline-none focus:ring-2 focus:ring-[#087A5B]/20"
            />
          </div>
          {searchResults.length > 0 && (
            <ul
              role="listbox"
              aria-label="Location search results"
              className="absolute z-40 mt-1 max-h-56 w-full overflow-auto rounded-lg border border-[#DCE8E1] bg-white py-1 shadow-lg"
            >
              {searchResults.map((res, idx) => (
                <li key={`${res.label}-${idx}`}>
                  <button
                    type="button"
                    onClick={() => {
                      addLocationItem({
                        ...res,
                        selection_source: isMandatoryStrategy ? 'MANUAL' : 'PREFERRED',
                        is_mandatory: isMandatoryStrategy,
                      })
                      setSearchQuery('')
                      setSearchResults([])
                      setHasSearched(false)
                    }}
                    className="flex w-full items-center justify-between px-3 py-2 text-left text-xs hover:bg-[#E8F5EF]"
                  >
                    <span className="font-medium text-[#172923]">{res.label}</span>
                    <span className="text-[11px] font-semibold text-[#087A5B]">+ Add &amp; Pin</span>
                  </button>
                </li>
              ))}
            </ul>
          )}
          {searching && <p className="mt-1 text-[11px] text-[#64756D]">Searching locations…</p>}
          {!searching && hasSearched && searchQuery.trim() && searchResults.length === 0 && (
            <p className="mt-1 text-[11px] text-[#64756D]">
              No catalog match for &ldquo;{searchQuery.trim()}&rdquo;. Click the map below or add it manually.
            </p>
          )}
          {searchError && <p className="mt-1 text-[11px] text-amber-700">{searchError}</p>}
          {duplicateNotice && (
            <p className="mt-1 text-[11px] font-medium text-[#064B3C]">{duplicateNotice}</p>
          )}
        </div>

        <button
          type="button"
          onClick={() => setMapOpen((prev) => !prev)}
          className="inline-flex items-center justify-center gap-2 rounded-lg border border-[#B7DFCE] bg-[#E8F5EF] px-4 py-2 text-xs font-semibold text-[#064B3C] hover:bg-[#d7efe4]"
        >
          <MapIcon className="size-4" />
          {mapOpen ? 'Hide Interactive Map' : 'Open Interactive Map'}
        </button>
      </div>

      {/* Interactive OpenStreetMap + Leaflet Picker Panel */}
      {mapOpen && (
        <div
          data-testid="interactive-map-picker"
          className="space-y-3 rounded-xl border border-[#DCE8E1] bg-[#F5FAF7] p-3.5 sm:p-4"
        >
          <div>
            <h4 className="text-xs font-semibold text-[#07372F]">
              Click anywhere on the map to pin a location
            </h4>
            <p className="text-[11px] text-[#64756D]">
              Zoom, drag, and click any city or region to record coordinates automatically.
            </p>
          </div>

          <LocationMap
            locations={locations}
            selectedLocationId={selectedLocationId}
            focusCoordinates={focusCoordinates}
            onMapClick={handleMapClick}
            onMarkerClick={handleMarkerClick}
            onRemoveLocation={removeById}
            interactive
            tileUrl={tileUrl}
          />

          {pinLoading && (
            <p className="text-xs font-medium text-[#087A5B]">
              Identifying location details from coordinates…
            </p>
          )}
          {pinWarning && (
            <p className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800">
              {pinWarning}
            </p>
          )}
        </div>
      )}

      {/* Manual Multi-Field Entry */}
      <form
        onSubmit={handleManualAdd}
        className="grid gap-2.5 rounded-xl border border-slate-200 bg-slate-50/70 p-3.5 sm:grid-cols-3 lg:grid-cols-6"
      >
        <div>
          <label htmlFor="man-country" className="block text-[11px] font-medium text-slate-600">
            Country
          </label>
          <input
            id="man-country"
            type="text"
            value={manualForm.country}
            onChange={(e) => {
              const nextCountry = e.target.value
              setManualForm((p) => ({
                ...p,
                country: nextCountry,
                state:
                  nextCountry.trim().toLowerCase() === 'india'
                    ? EXPANDED_INDIAN_STATES.includes(p.state)
                      ? p.state
                      : 'Karnataka'
                    : EXPANDED_INDIAN_STATES.includes(p.state) && p.country.trim().toLowerCase() === 'india'
                      ? ''
                      : p.state,
              }))
            }}
            className="mt-0.5 w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
          />
        </div>
        <div>
          <label htmlFor="man-state" className="block text-[11px] font-medium text-slate-600">
            State / Region
          </label>
          {manualForm.country.trim().toLowerCase() === 'india' ? (
            <select
              id="man-state"
              value={manualForm.state}
              onChange={(e) => setManualForm((p) => ({ ...p, state: e.target.value }))}
              className="mt-0.5 w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
            >
              {EXPANDED_INDIAN_STATES.map((st) => (
                <option key={st} value={st}>
                  {st}
                </option>
              ))}
            </select>
          ) : (
            <input
              id="man-state"
              type="text"
              value={manualForm.state}
              onChange={(e) => setManualForm((p) => ({ ...p, state: e.target.value }))}
              placeholder="Province / Region (optional)"
              className="mt-0.5 w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
            />
          )}
        </div>
        <div>
          <label htmlFor="man-district" className="block text-[11px] font-medium text-slate-600">
            District
          </label>
          <input
            id="man-district"
            type="text"
            value={manualForm.district}
            onChange={(e) => setManualForm((p) => ({ ...p, district: e.target.value }))}
            placeholder="Optional"
            className="mt-0.5 w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
          />
        </div>
        <div>
          <label htmlFor="man-city" className="block text-[11px] font-medium text-slate-600">
            City
          </label>
          <input
            id="man-city"
            type="text"
            value={manualForm.city}
            onChange={(e) => setManualForm((p) => ({ ...p, city: e.target.value }))}
            placeholder="Optional"
            className="mt-0.5 w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
          />
        </div>
        <div>
          <label htmlFor="man-area" className="block text-[11px] font-medium text-slate-600">
            Area / Postal
          </label>
          <input
            id="man-area"
            type="text"
            value={manualForm.area}
            onChange={(e) => setManualForm((p) => ({ ...p, area: e.target.value }))}
            placeholder="Locality / PIN"
            className="mt-0.5 w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
          />
        </div>
        <div className="flex items-end">
          <button
            type="submit"
            className="inline-flex w-full items-center justify-center gap-1.5 rounded-lg bg-[#087A5B] px-3 py-1.5 text-xs font-semibold text-white hover:bg-[#06634A]"
          >
            <Plus className="size-3.5" />
            Add Location
          </button>
        </div>
      </form>

      {/* Selected Locations Review List */}
      <div className="space-y-2">
        <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
          <span className="font-semibold text-[#172923]">
            Selected Locations ({locations.length})
          </span>
          {isMandatoryStrategy && (
            <span className="inline-flex items-center gap-1 font-medium text-[#064B3C]">
              <Lock className="size-3" />
              Mandatory Target Locked
              <InfoPopover {...METRIC_INFO_COPY.mandatoryLocation} align="right" />
            </span>
          )}
        </div>

        {locations.length === 0 ? (
          <div className="rounded-lg border border-dashed border-[#DCE8E1] p-4 text-center text-xs text-[#64756D]">
            {isMandatoryStrategy
              ? 'Search, click the map, or add the mandatory location where you want to launch.'
              : 'Optional: Add preferred states/cities or leave empty to discover promising regional markets.'}
          </div>
        ) : (
          <ul className="space-y-2">
            {locations.map((loc, idx) => {
              const isSelected = Boolean(selectedLocationId && loc.id === selectedLocationId)
              return (
                <li
                  key={loc.id}
                  onClick={() => handleMarkerClick(loc)}
                  className={`flex flex-wrap items-center justify-between gap-3 rounded-xl border p-3 text-xs transition-colors ${
                    isSelected
                      ? 'border-[#087A5B] bg-[#E8F5EF]/70 ring-1 ring-[#087A5B]/30'
                      : loc.is_mandatory
                        ? 'border-[#B7DFCE] bg-[#E8F5EF]/40'
                        : 'border-[#DCE8E1] bg-white hover:border-[#b7d2c4]'
                  }`}
                >
                  <div className="min-w-0 flex-1 space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <Compass className="size-3.5 shrink-0 text-[#087A5B]" />
                      <span className="font-semibold text-slate-900">{loc.label}</span>
                      {loc.is_mandatory ? (
                        <StatusBadge value="Mandatory" />
                      ) : (
                        <StatusBadge value={loc.selection_source === 'MAP' ? 'Map Pin' : 'Preferred'} />
                      )}
                      {isValidCoordinatePair(loc.latitude, loc.longitude) && (
                        <span className="font-mono text-[11px] text-slate-500">
                          ({Number(loc.latitude).toFixed(4)}, {Number(loc.longitude).toFixed(4)})
                        </span>
                      )}
                    </div>
                    <div className="flex flex-wrap gap-2" onClick={(e) => e.stopPropagation()}>
                      <input
                        type="text"
                        value={loc.city || ''}
                        onChange={(e) => updateFieldById(loc.id, 'city', e.target.value)}
                        placeholder="City"
                        aria-label={`Edit city for ${loc.label}`}
                        className="w-32 rounded border border-slate-200 px-2 py-0.5 text-[11px]"
                      />
                      <input
                        type="text"
                        value={loc.district || ''}
                        onChange={(e) => updateFieldById(loc.id, 'district', e.target.value)}
                        placeholder="District"
                        aria-label={`Edit district for ${loc.label}`}
                        className="w-32 rounded border border-slate-200 px-2 py-0.5 text-[11px]"
                      />
                      <input
                        type="text"
                        value={loc.postal_code || ''}
                        onChange={(e) => updateFieldById(loc.id, 'postal_code', e.target.value)}
                        placeholder="Postal code"
                        aria-label={`Edit postal code for ${loc.label}`}
                        className="w-24 rounded border border-slate-200 px-2 py-0.5 text-[11px]"
                      />
                    </div>
                  </div>

                  <div className="flex items-center gap-1.5" onClick={(e) => e.stopPropagation()}>
                    {!isMandatoryStrategy && (
                      <button
                        type="button"
                        onClick={() => toggleMandatoryById(loc.id)}
                        className={`rounded border px-2 py-1 text-[11px] font-medium ${
                          loc.is_mandatory
                            ? 'border-[#B7DFCE] bg-[#E8F5EF] text-[#064B3C]'
                            : 'border-[#DCE8E1] text-[#64756D] hover:bg-[#F5FAF7]'
                        }`}
                      >
                        {loc.is_mandatory ? 'Mandatory' : 'Mark Mandatory'}
                      </button>
                    )}
                    <button
                      type="button"
                      aria-label="Move up"
                      onClick={() => moveById(loc.id, -1)}
                      disabled={idx === 0}
                      className="rounded border border-slate-200 p-1 text-slate-500 hover:bg-slate-50 disabled:opacity-40"
                    >
                      <ArrowUp className="size-3.5" />
                    </button>
                    <button
                      type="button"
                      aria-label="Move down"
                      onClick={() => moveById(loc.id, 1)}
                      disabled={idx === locations.length - 1}
                      className="rounded border border-slate-200 p-1 text-slate-500 hover:bg-slate-50 disabled:opacity-40"
                    >
                      <ArrowDown className="size-3.5" />
                    </button>
                    <button
                      type="button"
                      aria-label={`Remove ${loc.label}`}
                      onClick={() => removeById(loc.id)}
                      className="rounded border border-rose-200 p-1 text-rose-600 hover:bg-rose-50"
                    >
                      <Trash2 className="size-3.5" />
                    </button>
                  </div>
                </li>
              )
            })}
          </ul>
        )}
      </div>
    </div>
  )
}

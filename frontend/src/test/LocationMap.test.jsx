import { fireEvent, render, screen } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'

const mockFlyTo = vi.fn()
const mockSetView = vi.fn()
const mockFitBounds = vi.fn()

let capturedMapProps = null
let capturedTileProps = null
let capturedClickHandler = null

vi.mock('leaflet', () => ({
  default: {
    icon: vi.fn((opts) => ({ ...opts })),
    latLngBounds: vi.fn((points) => ({
      isValid: () => Array.isArray(points) && points.length > 0,
      points,
    })),
  },
}))

vi.mock('react-leaflet', () => ({
  MapContainer: ({ center, zoom, children }) => {
    capturedMapProps = { center, zoom }
    return (
      <div
        data-testid="mock-leaflet-container"
        data-center={JSON.stringify(center)}
        data-zoom={String(zoom)}
        onClick={() => capturedClickHandler?.({ latlng: { lat: 12.97159876, lng: 77.59456212 } })}
      >
        {children}
      </div>
    )
  },
  TileLayer: ({ url, attribution, eventHandlers }) => {
    capturedTileProps = { url, attribution }
    return (
      <div
        data-testid="mock-osm-tilelayer"
        data-url={url}
        data-attribution={attribution}
        onDoubleClick={() => eventHandlers?.tileerror?.()}
      />
    )
  },
  Marker: ({ position, children, eventHandlers }) => (
    <div
      data-testid="leaflet-marker"
      data-lat={position[0]}
      data-lon={position[1]}
      onClick={(e) => {
        e.stopPropagation()
        eventHandlers?.click?.()
      }}
    >
      {children}
    </div>
  ),
  CircleMarker: ({ center }) => (
    <div data-testid="leaflet-circle-highlight" data-lat={center[0]} data-lon={center[1]} />
  ),
  Popup: ({ children }) => <div data-testid="leaflet-popup">{children}</div>,
  useMapEvents: (handlers) => {
    capturedClickHandler = handlers?.click || null
    return null
  },
  useMap: () => ({
    flyTo: mockFlyTo,
    setView: mockSetView,
    fitBounds: mockFitBounds,
  }),
}))

import {
  DEFAULT_INDIA_CENTER,
  DEFAULT_INDIA_ZOOM,
  DEFAULT_OSM_TILE_URL,
  LocationMap,
} from '../components/map/LocationMap'

describe('LocationMap (OpenStreetMap + Leaflet)', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    capturedMapProps = null
    capturedTileProps = null
    capturedClickHandler = null
  })

  it('renders map with default India center, zoom, OSM tile URL, and attribution', () => {
    render(<LocationMap locations={[]} />)

    expect(screen.getByTestId('osm-leaflet-map')).toBeInTheDocument()
    expect(capturedMapProps).toEqual({
      center: DEFAULT_INDIA_CENTER,
      zoom: DEFAULT_INDIA_ZOOM,
    })
    expect(capturedTileProps.url).toBe(DEFAULT_OSM_TILE_URL)
    expect(capturedTileProps.attribution).toMatch(/OpenStreetMap/i)
    expect(screen.getByText(/0 pinned markers/i)).toBeInTheDocument()
  })

  it('captures clicked coordinates normalized to 6 decimal places', () => {
    const onMapClick = vi.fn()
    render(<LocationMap locations={[]} onMapClick={onMapClick} />)

    fireEvent.click(screen.getByTestId('mock-leaflet-container'))

    expect(onMapClick).toHaveBeenCalledOnce()
    expect(onMapClick).toHaveBeenCalledWith({
      latitude: 12.971599,
      longitude: 77.594562,
    })
  })

  it('renders multiple markers and removes marker when locations update', () => {
    const initial = [
      { id: 'loc-1', label: 'Kochi, Kerala', latitude: 9.9312, longitude: 76.2673 },
      { id: 'loc-2', label: 'Coimbatore, Tamil Nadu', latitude: 11.0168, longitude: 76.9558 },
    ]

    const { rerender } = render(<LocationMap locations={initial} />)
    expect(screen.getAllByTestId('leaflet-marker')).toHaveLength(2)
    expect(screen.getByText(/2 pinned markers/i)).toBeInTheDocument()

    rerender(<LocationMap locations={[initial[0]]} />)
    expect(screen.getAllByTestId('leaflet-marker')).toHaveLength(1)
    expect(screen.getByText('Kochi, Kerala')).toBeInTheDocument()
  })

  it('focuses map viewport when focusCoordinates changes and supports Fit All Markers', () => {
    const twoLocs = [
      { id: 'loc-1', label: 'Kochi, Kerala', latitude: 9.9312, longitude: 76.2673 },
      { id: 'loc-2', label: 'Guwahati, Assam', latitude: 26.1445, longitude: 91.7362 },
    ]

    render(
      <LocationMap
        locations={twoLocs}
        selectedLocationId="loc-1"
        focusCoordinates={{ latitude: 9.9312, longitude: 76.2673, zoom: 11, key: 'focus-kochi' }}
      />,
    )

    expect(mockFlyTo).toHaveBeenCalledWith([9.9312, 76.2673], 11, { duration: 0.55 })
    expect(screen.getByTestId('leaflet-circle-highlight')).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: /Fit All Markers/i }))
    expect(mockFitBounds).toHaveBeenCalledOnce()
  })

  it('handles invalid coordinates safely and surfaces tile error notice without crashing', () => {
    const mixed = [
      { id: 'bad-1', label: 'Out of bounds', latitude: 145.0, longitude: 200.0 },
      { id: 'good-1', label: 'Bengaluru, Karnataka', latitude: 12.9716, longitude: 77.5946 },
    ]

    render(<LocationMap locations={mixed} />)
    expect(screen.getAllByTestId('leaflet-marker')).toHaveLength(1)
    expect(screen.getByText(/1 selected entry has invalid or missing coordinates/i)).toBeInTheDocument()

    fireEvent.doubleClick(screen.getByTestId('mock-osm-tilelayer'))
    expect(screen.getByRole('alert')).toHaveTextContent(/OpenStreetMap tiles could not be loaded/i)
  })

  it('extracts worldwide Strategy A/B markers across non-India continents safely', async () => {
    const { extractVerifiedMapMarkers } = await import('../utils/formatters')
    const markers = extractVerifiedMapMarkers({
      locationOutput: {
        recommendations: [
          {
            location: 'Japan',
            country: 'Japan',
            rank: 1,
            suggested_cities: ['Tokyo', 'Kyoto'],
            latitude: 35.6762,
            longitude: 139.6503,
            selection_type: 'AI_DISCOVERED',
            is_mandatory: false,
            confidence: 'medium',
          },
          {
            location: 'Brazil',
            country: 'Brazil',
            rank: 2,
            suggested_cities: ['São Paulo'],
            latitude: -23.5505,
            longitude: -46.6333,
            selection_type: 'MANDATORY',
            is_mandatory: true,
            confidence: 'high',
          },
          {
            location: 'Australia',
            country: 'Australia',
            rank: 3,
            suggested_cities: ['Sydney'],
            latitude: -33.8688,
            longitude: 151.2093,
            selection_type: 'AI_DISCOVERED',
            is_mandatory: false,
            confidence: 'medium',
          },
        ],
      },
    })

    expect(markers).toHaveLength(3)
    expect(markers.map((m) => m.title)).toEqual(['Japan', 'Brazil', 'Australia'])
    expect(markers.map((m) => m.city)).toEqual(['Tokyo', 'São Paulo', 'Sydney'])

    render(<LocationMap locations={markers} />)
    expect(screen.getAllByTestId('leaflet-marker')).toHaveLength(3)
    expect(screen.getByText(/Brazil/i)).toBeInTheDocument()
  })
})

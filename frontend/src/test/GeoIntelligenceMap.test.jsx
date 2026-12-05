import { describe, it, expect, vi } from 'vitest'
import { render, screen } from '@testing-library/react'

// Mock mapbox-gl entirely since it cannot run in jsdom
vi.mock('mapbox-gl', () => {
  const mockMap = {
    addControl: vi.fn(),
    on: vi.fn(),
    fitBounds: vi.fn(),
    flyTo: vi.fn(),
    remove: vi.fn(),
  }
  const mockMarker = {
    setLngLat: vi.fn().mockReturnThis(),
    setPopup: vi.fn().mockReturnThis(),
    addTo: vi.fn().mockReturnThis(),
    remove: vi.fn(),
  }
  const mockPopup = {
    setDOMContent: vi.fn().mockReturnThis(),
    offset: vi.fn().mockReturnThis(),
  }
  return {
    default: {
      Map: vi.fn(() => mockMap),
      Marker: vi.fn(() => mockMarker),
      Popup: vi.fn(() => mockPopup),
      NavigationControl: vi.fn(),
      LngLatBounds: vi.fn(() => ({ extend: vi.fn() })),
      accessToken: null,
    },
  }
})

// Mock the CSS import
vi.mock('mapbox-gl/dist/mapbox-gl.css', () => ({}))

import { GeoIntelligenceMap } from '../components/map/GeoIntelligenceMap'

const validMarkers = [
  {
    id: 'geo-Karnataka',
    title: 'Karnataka',
    state: 'Karnataka',
    city: 'Bengaluru',
    latitude: 12.97,
    longitude: 77.59,
    suitabilityStatus: 'SUITABLE',
    overallScore: 0.85,
    confidence: 'HIGH',
    source: 'Geo-Intelligence Agent',
  },
]

describe('GeoIntelligenceMap', () => {
  it('renders no-coordinates state when no markers and no token', () => {
    render(<GeoIntelligenceMap markers={[]} accessToken="" />)
    expect(screen.getByTestId('map-no-coordinates')).toBeInTheDocument()
  })

  it('renders no-coordinates state when markers array is empty', () => {
    render(<GeoIntelligenceMap markers={[]} accessToken="pk.test-token" />)
    expect(screen.getByTestId('map-no-coordinates')).toBeInTheDocument()
  })

  it('renders missing-token state when markers present but no token', () => {
    render(<GeoIntelligenceMap markers={validMarkers} accessToken="" />)
    expect(screen.getByTestId('map-missing-token')).toBeInTheDocument()
    // Should show coordinate list
    expect(screen.getByText('Karnataka')).toBeInTheDocument()
  })

  it('renders coordinate list in missing-token state', () => {
    render(<GeoIntelligenceMap markers={validMarkers} accessToken="" />)
    const panel = screen.getByTestId('map-missing-token')
    expect(panel).toHaveTextContent('Mapbox Access Token Not Configured')
  })

  it('renders mapbox-canvas container when token and markers provided', () => {
    render(<GeoIntelligenceMap markers={validMarkers} accessToken="pk.test.valid_token" />)
    expect(screen.getByTestId('mapbox-canvas')).toBeInTheDocument()
  })

  it('renders error state when error prop is provided', () => {
    render(<GeoIntelligenceMap markers={[]} error="Connection failed" />)
    expect(screen.getByRole('alert')).toBeInTheDocument()
    expect(screen.getByRole('alert')).toHaveTextContent('Connection failed')
  })

  it('renders loading state when loading prop is true', () => {
    render(<GeoIntelligenceMap markers={[]} loading={true} />)
    expect(screen.getByText(/Loading geographic intelligence/i)).toBeInTheDocument()
  })
})

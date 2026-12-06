import { render, screen, fireEvent } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import { LocationMap, DEFAULT_WORLD_CENTER, DEFAULT_WORLD_ZOOM } from '../components/map/LocationMap'
import { InteractiveLocationPicker } from '../components/map/InteractiveLocationPicker'
import { StrategyResultsView } from '../components/expansion/StrategyResultsView'

const mockSetView = vi.fn()
const mockFlyTo = vi.fn()
const mockFitBounds = vi.fn()

vi.mock('react-leaflet', () => ({
  MapContainer: ({ children }) => <div data-testid="mock-map">{children}</div>,
  TileLayer: () => null,
  Marker: ({ children }) => <div>{children}</div>,
  CircleMarker: () => null,
  Popup: ({ children }) => <div>{children}</div>,
  useMapEvents: () => null,
  useMap: () => ({
    setView: mockSetView,
    flyTo: mockFlyTo,
    fitBounds: mockFitBounds,
  }),
}))

describe('Chinese Marble Statue Scenario Frontend Improvements', () => {
  it('supports World View reset on LocationMap', () => {
    render(<LocationMap locations={[]} />)
    const worldBtn = screen.getByRole('button', { name: /World View/i })
    fireEvent.click(worldBtn)
    expect(mockSetView).toHaveBeenCalledWith(DEFAULT_WORLD_CENTER, DEFAULT_WORLD_ZOOM)
  })

  it('switches InteractiveLocationPicker state input to free text for non-India countries', () => {
    const onChange = vi.fn()
    render(<InteractiveLocationPicker strategy="MANDATORY_TARGET_LOCATION" locations={[]} onChange={onChange} />)

    const countryInput = screen.getByLabelText(/^Country$/i)
    fireEvent.change(countryInput, { target: { value: 'Singapore' } })
    const stateInput = screen.getByLabelText(/State \/ Region/i)
    expect(stateInput.tagName).toBe('INPUT')

    fireEvent.click(screen.getByRole('button', { name: /Add Location/i }))
    expect(onChange).toHaveBeenCalled()
    expect(onChange.mock.calls[0][0][0].country).toBe('Singapore')
  })

  it('renders Strategy A 7-dimension cards and Strategy B multi-opportunity portfolio & landed cost', () => {
    render(
      <MemoryRouter>
        <StrategyResultsView
          strategy="MANDATORY_TARGET_LOCATION"
          jobId="job-1"
          product={{ name: 'Guardian Statue' }}
          resultsData={{
            agents: [
              {
                agent_name: 'location_recommender',
                output_data: {
                  recommendations: [
                    {
                      rank: 1,
                      location: 'Singapore',
                      confidence: 'LOW',
                      why_selected: 'Luxury hospitality demand',
                      market_dimensions: [
                        { dimension: 'market_demand', label: 'Market demand', status: 'PARTIAL', summary: 'Boutique stone art demand' },
                      ],
                    },
                  ],
                },
              },
              {
                agent_name: 'business_growth_optimizer',
                output_data: {
                  launch_readiness: 'NEEDS_FINANCIAL_OR_EVIDENCE_DATA',
                  confidence: 'LOW',
                  strategy_b_opportunity_portfolio: [
                    {
                      track_key: 'LOCATION_INSPIRED_COLLECTION',
                      rank: 1,
                      composite_score: 79.4,
                      title: 'Co-Create a Distinct Regional Heritage Collection',
                      suitability: 'RECOMMENDED',
                      evidence_confidence: 'LOW',
                      commercial_opportunity_potential: 'HIGH',
                      summary: 'Eliminates heavy 380 kg freight bottleneck.',
                      cultural_and_craft_alignment: 'Respects origin authenticity.',
                      what_to_change_or_build: ['Partner with vetted local carving workshops.'],
                    },
                  ],
                  strategy_b_value_discovery: {
                    natural_resources: { status: 'REQUIRES_LOCAL_VERIFICATION', assessment: 'Regional stone quarries', verification_step: 'Audit quarries' },
                  },
                  landed_cost_model: {
                    source_currency: 'CNY',
                    unit_manufacturing_cost: '17430.00',
                    domestic_wholesale_spread: '8570.00',
                    domestic_wholesale_margin_pct: '32.96',
                    domestic_retail_spread: '20570.00',
                    domestic_retail_gross_margin_pct: '54.13',
                    export_net_margin_verified: false,
                    unverified_cost_count: 10,
                    interpretation_note: 'Domestic ex-factory spread only.',
                  },
                },
              },
            ],
          }}
        />
      </MemoryRouter>,
    )

    expect(screen.getByText(/Ranked Multi-Opportunity Portfolio/i)).toBeInTheDocument()
    expect(screen.getByText(/Co-Create a Distinct Regional Heritage Collection/i)).toBeInTheDocument()
    expect(screen.getByText(/Target-Location Value Discovery/i)).toBeInTheDocument()
    expect(screen.getByText(/Commercial Spreads & 17-Component Export Landed-Cost Model/i)).toBeInTheDocument()
    expect(screen.getByText(/CNY 17430\.00/i)).toBeInTheDocument()
  })
})

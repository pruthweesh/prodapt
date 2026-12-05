import { fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'

const mockUseAuth = vi.fn()
const mockUseWorkspace = vi.fn()

vi.mock('../context/AuthContext', () => ({
  useAuth: () => mockUseAuth(),
  useOptionalAuth: () => mockUseAuth(),
}))

vi.mock('../context/WorkspaceContext', () => ({
  useWorkspace: () => mockUseWorkspace(),
}))

vi.mock('../components/map/LocationMap', () => ({
  LocationMap: () => <div data-testid="mock-location-map" />,
}))

import { AnalysisRunSelect } from '../components/common/AnalysisRunSelect'
import { BrandLogo } from '../components/common/BrandLogo'
import { StrategyResultsView } from '../components/expansion/StrategyResultsView'
import { DashboardPage } from '../pages/DashboardPage'
import { formatAnalysisRunName, translateTechnicalLabel } from '../utils/formatters'

describe('Final UX, Human-Readable Runs & Business Recommendations Upgrade', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    mockUseAuth.mockReturnValue({
      user: { full_name: 'Asha Menon', email: 'asha@example.com' },
      isAuthenticated: true,
      logout: vi.fn(),
    })
    mockUseWorkspace.mockReturnValue({
      products: [
        { id: 'prod-1', name: 'Premium Wooden Sofa', product_type: 'HARD', category: 'Furniture', currency: 'INR' },
        { id: 'prod-2', name: 'Malabar Pepper Masala', product_type: 'HARD', category: 'Food', currency: 'INR' },
      ],
      jobs: [
        {
          job_id: 'run-uuid-001',
          product_id: 'prod-1',
          display_name: 'Premium Wooden Sofa — Market Discovery · Dec 05, 10:30',
          expansion_strategy: 'DISCOVER_BEST_MARKETS',
          status: 'COMPLETED',
          current_stage: 'completed',
          created_at: '2026-12-05T10:30:00Z',
        },
        {
          job_id: 'run-uuid-002',
          product_id: 'prod-2',
          expansion_strategy: 'MANDATORY_TARGET_LOCATION',
          status: 'COMPLETED',
          current_stage: 'completed',
          created_at: '2026-12-05T09:15:00Z',
        },
      ],
      registerProduct: vi.fn(),
      registerJob: vi.fn(),
      addToast: vi.fn(),
    })
  })

  it('formats human-readable run names and translates technical backend labels', () => {
    expect(
      formatAnalysisRunName(
        {
          job_id: 'abc-123',
          product_id: 'prod-2',
          expansion_strategy: 'MANDATORY_TARGET_LOCATION',
          created_at: '2026-12-05T09:15:00Z',
        },
        [{ id: 'prod-2', name: 'Malabar Pepper Masala' }],
      ),
    ).toContain('Malabar Pepper Masala — Mandatory Target')

    expect(translateTechnicalLabel('CANDIDATE')).toBe('Potential option to evaluate')
    expect(translateTechnicalLabel('UNKNOWN_DATE')).toBe('Publication date unavailable')
    expect(translateTechnicalLabel('SEARCH_RESULT_ONLY')).toBe('Based on search summary; full page not independently verified')
    expect(translateTechnicalLabel('DETERMINISTIC_FALLBACK')).toBe('Standard rule-based analysis used')
    expect(translateTechnicalLabel('INSUFFICIENT_EVIDENCE')).toBe('Not enough reliable information')
    expect(translateTechnicalLabel('RECOMMENDED')).toBe('Recommended')
    expect(translateTechnicalLabel('NOT_RECOMMENDED')).toBe('Not recommended')
  })

  it('shows human-readable analysis names and collapsed technical lookup on DashboardPage', () => {
    render(
      <MemoryRouter>
        <DashboardPage />
      </MemoryRouter>,
    )

    expect(screen.getByText('Premium Wooden Sofa — Market Discovery · Dec 05, 10:30')).toBeInTheDocument()
    expect(screen.getByText(/Malabar Pepper Masala — Mandatory Target/i)).toBeInTheDocument()
    // Raw UUID is NOT shown as primary label
    expect(screen.queryByText('run-uuid-001')).not.toBeInTheDocument()

    // Technical ID lookup starts collapsed cleanly
    const toggle = screen.getByRole('button', { name: /Open Saved Record by Technical ID/i })
    expect(toggle).toHaveAttribute('aria-expanded', 'false')
    fireEvent.click(toggle)
    expect(toggle).toHaveAttribute('aria-expanded', 'true')
    expect(screen.getByLabelText('Record UUID')).toBeInTheDocument()
  })

  it('supports searching runs by product or method in AnalysisRunSelect without exposing UUID clutter', () => {
    const onChange = vi.fn()
    render(
      <AnalysisRunSelect
        value="run-uuid-001"
        onChange={onChange}
        jobs={[
          {
            job_id: 'run-uuid-001',
            display_name: 'Premium Wooden Sofa — Market Discovery · Dec 05, 10:30',
            status: 'COMPLETED',
          },
          {
            job_id: 'run-uuid-002',
            product_id: 'prod-2',
            expansion_strategy: 'MANDATORY_TARGET_LOCATION',
            status: 'COMPLETED',
          },
          {
            job_id: 'run-uuid-003',
            display_name: 'Ergonomic Office Chair — Market Discovery',
            status: 'COMPLETED',
          },
          {
            job_id: 'run-uuid-004',
            display_name: 'Smart RO Water Purifier — Specific Market Analysis',
            status: 'COMPLETED',
          },
        ]}
      />,
    )

    const searchBox = screen.getByPlaceholderText(/Filter by product, method, or date/i)
    fireEvent.change(searchBox, { target: { value: 'Masala' } })

    expect(screen.getByText(/Malabar Pepper Masala — Mandatory Target/i)).toBeInTheDocument()
    expect(screen.queryByText(/Premium Wooden Sofa/i)).not.toBeInTheDocument()

    // Technical ID toggle works on demand
    fireEvent.click(screen.getByRole('button', { name: /Technical ID/i }))
    expect(screen.getByText(/run-uuid-001/)).toBeInTheDocument()
  })

  it('renders enlarged responsive brand logo without cropping', () => {
    render(
      <MemoryRouter>
        <BrandLogo size="md" />
      </MemoryRouter>,
    )
    const img = screen.getByAltText(/Prodapt/i)
    expect(img).toHaveAttribute('src', '/brand/prodapt-logo.png')
    expect(img.className).toContain('object-contain')
    expect(img.className).toContain('h-11')
  })

  it('renders structured action groups, keep-unchanged guidance, and translated channel cards in StrategyResultsView', () => {
    const resultsData = {
      agents: [
        {
          agent_name: 'location_recommender',
          output_data: {
            expansion_strategy: 'DISCOVER_BEST_MARKETS',
            confidence: 'MEDIUM',
            recommendations: [
              {
                rank: 1,
                location: 'Kochi, Kerala',
                selection_type: 'PREFERRED',
                confidence: 'MEDIUM',
                why_selected: 'Strong urban furniture showroom ecosystem.',
              },
            ],
          },
        },
        {
          agent_name: 'business_growth_optimizer',
          output_data: {
            product_domain: 'Furniture & Bulky Home Furnishings',
            overall_business_assessment: 'Focus on experience showrooms and assembly-ready delivery in Kochi.',
            launch_readiness: 'READY',
            confidence: 'MEDIUM',
            no_modification_justified: true,
            keep_unchanged: [
              'No product modification is currently justified by the available evidence.',
              'Keep solid teak frame engineering untouched.',
            ],
            synthesized_recommendations: [
              {
                title: 'Add local moisture-care guide card',
                action_disposition: 'CHANGE_RECOMMENDED',
                what_to_do: 'Include concise Malayalam + English timber care card.',
                why_recommended: 'Coastal humidity awareness protects finish longevity.',
                implementation_guidance: ['Print 1-page care insert in warranty folder.'],
              },
              {
                title: 'Evaluate interior architect trade program',
                action_disposition: 'OPTIONAL_NEEDS_VALIDATION',
                what_to_do: 'Share CAD sheet with 15 Kochi studios.',
                validation_needed: 'Confirm B2B delivery lead times first.',
              },
            ],
            distribution_strategy: [
              {
                channel: 'experience_center_retail',
                title: 'Prioritize Experience Center Retail in Kochi',
                suitability: 'RECOMMENDED',
                what_to_do: 'Partner with 2 local furniture showrooms.',
                why_recommended: 'High-ticket furniture converts with in-person touch.',
                product_relevance: 'Showcases wood grain and comfort.',
                implementation_guidance: ['Install corner display with fabric swatches.'],
                risks_and_tradeoffs: ['Display stock capital lock-up.'],
                confidence: 'MEDIUM',
              },
              {
                channel: 'general_retail',
                title: 'Avoid General Retail in Kochi',
                suitability: 'NOT_RECOMMENDED',
                what_to_do: 'Do not distribute through general grocery/kirana stores.',
                why_recommended: 'Incompatible with bulky assembly furniture.',
                confidence: 'HIGH',
              },
            ],
          },
        },
      ],
    }

    render(
      <MemoryRouter>
        <StrategyResultsView
          jobId="run-uuid-001"
          product={{ name: 'Premium Wooden Sofa', category: 'Furniture' }}
          strategy="DISCOVER_BEST_MARKETS"
          resultsData={resultsData}
        />
      </MemoryRouter>,
    )

    expect(screen.getByTestId('business-decision-sections')).toBeInTheDocument()
    expect(
      screen.getAllByText(/No product modification is currently justified by the available evidence/i).length,
    ).toBeGreaterThanOrEqual(1)
    expect(screen.getByText('Recommended Changes')).toBeInTheDocument()
    expect(screen.getByText('Keep As It Is')).toBeInTheDocument()
    expect(screen.getByText('Optional / Needs Further Validation')).toBeInTheDocument()
    expect(screen.getByText('Not Recommended for This Product')).toBeInTheDocument()
    expect(screen.getByText('Prioritize Experience Center Retail in Kochi')).toBeInTheDocument()
    expect(screen.getAllByText('Recommended').length).toBeGreaterThanOrEqual(1)
    expect(screen.getAllByText('Not recommended').length).toBeGreaterThanOrEqual(1)
    expect(screen.queryByText(/\bCANDIDATE\b/)).not.toBeInTheDocument()
  })
})

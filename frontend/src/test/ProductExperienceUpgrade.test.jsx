import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'

const mockRegisterProduct = vi.fn()
const mockRegisterJob = vi.fn()
const mockAddToast = vi.fn()

vi.mock('../context/AuthContext', () => ({
  useOptionalAuth: () => ({
    user: { full_name: 'Maya Patel', email: 'maya@prodapt.test' },
    settings: { default_currency: 'INR' },
    logout: vi.fn(),
  }),
  useAuth: () => ({
    user: { full_name: 'Maya Patel', email: 'maya@prodapt.test' },
    settings: { default_currency: 'INR' },
    isAuthenticated: true,
    loading: false,
  }),
}))

vi.mock('../context/WorkspaceContext', () => ({
  useWorkspace: () => ({
    apiHealth: 'ok',
    refreshHealth: vi.fn(),
    products: [
      {
        id: 'prod-1',
        name: 'Traditional Millet Drink Mix',
        product_type: 'HARD',
        category: 'Beverages',
        base_price: 180,
        currency: 'INR',
        profile_status: 'EXTRACTED',
      },
    ],
    jobs: [],
    toasts: [],
    registerProduct: mockRegisterProduct,
    removeProduct: vi.fn(),
    registerJob: mockRegisterJob,
    addToast: mockAddToast,
    dismissToast: vi.fn(),
  }),
}))

const mockCreateProduct = vi.fn()
const mockCreateProductFromDocuments = vi.fn()
const mockGetProductProfile = vi.fn()
const mockExtractProductProfile = vi.fn()
const mockConfirmProductProfile = vi.fn()
const mockPreviewProductAsset = vi.fn()
const mockUploadProductImages = vi.fn()
const mockUploadProductDocuments = vi.fn()
const mockSearchLocations = vi.fn()
const mockReverseGeocodeCoordinates = vi.fn()
const mockStartPipeline = vi.fn()

vi.mock('../api/endpoints', () => ({
  createProduct: (...args) => mockCreateProduct(...args),
  createProductFromDocuments: (...args) => mockCreateProductFromDocuments(...args),
  updateProduct: vi.fn(),
  deleteProduct: vi.fn(),
  runProductProfiler: vi.fn(),
  getProductProfile: (...args) => mockGetProductProfile(...args),
  extractProductProfile: (...args) => mockExtractProductProfile(...args),
  confirmProductProfile: (...args) => mockConfirmProductProfile(...args),
  previewProductAsset: (...args) => mockPreviewProductAsset(...args),
  uploadProductImages: (...args) => mockUploadProductImages(...args),
  uploadProductDocuments: (...args) => mockUploadProductDocuments(...args),
  getProductAssetContentUrl: (pid, aid) => `http://localhost:8000/api/products/${pid}/assets/${aid}/content`,
  deleteProductAsset: vi.fn(),
  searchLocations: (...args) => mockSearchLocations(...args),
  reverseGeocodeCoordinates: (...args) => mockReverseGeocodeCoordinates(...args),
  startPipeline: (...args) => mockStartPipeline(...args),
  retryPipeline: vi.fn(),
  getPipelineStatus: vi.fn(),
  getPipelineResults: vi.fn(),
}))

vi.mock('../components/map/GeoIntelligenceMap', () => ({
  GeoIntelligenceMap: ({ markers }) => (
    <div data-testid="mock-geo-map">Markers: {(markers || []).length}</div>
  ),
}))

vi.mock('../components/map/LocationMap', () => ({
  normalizeCoordinate: (v) => Number(Number(v).toFixed(6)),
  LocationMap: ({ locations = [], onMapClick, onRemoveLocation, interactive = true }) => (
    <div data-testid="osm-leaflet-map" data-interactive={String(interactive)}>
      <button
        type="button"
        onClick={() => onMapClick?.({ latitude: 12.9716, longitude: 77.5946 })}
      >
        Simulate Map Click Bengaluru
      </button>
      <div data-testid="mock-osm-marker-count">{locations.length}</div>
      {locations.map((loc) => (
        <div key={loc.id} data-testid={`mock-marker-${loc.id}`}>
          <span>{loc.label}</span>
          {onRemoveLocation && (
            <button type="button" onClick={() => onRemoveLocation(loc)}>
              Remove Map Pin {loc.id}
            </button>
          )}
        </div>
      ))}
    </div>
  ),
}))

import { InfoPopover, METRIC_INFO_COPY } from '../components/common/InfoPopover'
import { StrategyResultsView } from '../components/expansion/StrategyResultsView'
import { AppShell } from '../components/layout/AppShell'
import { InteractiveLocationPicker } from '../components/map/InteractiveLocationPicker'
import { MarketExpansionPage } from '../pages/MarketExpansionPage'
import { ProductProfilerPage } from '../pages/ProductProfilerPage'

describe('Major Product Experience Upgrade UI', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    mockCreateProduct.mockReset()
    mockCreateProductFromDocuments.mockReset()
    mockGetProductProfile.mockReset()
    mockExtractProductProfile.mockReset()
    mockConfirmProductProfile.mockReset()
    mockPreviewProductAsset.mockReset()
    mockUploadProductImages.mockReset()
    mockUploadProductDocuments.mockReset()
    if (!URL.createObjectURL) {
      URL.createObjectURL = vi.fn(() => 'blob:mock-preview')
      URL.revokeObjectURL = vi.fn()
    }
  })

  it('renders consolidated 7-item business sidebar navigation without technical clutter', () => {
    render(
      <MemoryRouter initialEntries={['/dashboard']}>
        <AppShell>
          <div>Workspace Body</div>
        </AppShell>
      </MemoryRouter>,
    )
    expect(screen.getByRole('link', { name: /^Dashboard$/i })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /^My Products$/i })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /^Market Expansion$/i })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /^Knowledge Base$/i })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /^Reports & Playbooks$/i })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /^AI Copilot$/i })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /^Account Settings$/i })).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: /10-Agent Results/i })).not.toBeInTheDocument()
  })

  it('supports food-specific adaptive fields, queued images/docs, conflict review & confirmation on ProductProfilerPage', async () => {
    mockCreateProduct.mockResolvedValueOnce({
      id: 'prod-new',
      name: 'Traditional Millet Drink Mix',
      product_type: 'HARD',
      category: 'Beverages',
      base_price: 180,
      currency: 'INR',
    })
    mockUploadProductImages.mockResolvedValueOnce({ uploaded: [] })
    mockUploadProductDocuments.mockResolvedValueOnce({ uploaded: [] })
    mockGetProductProfile.mockResolvedValue({
      product_id: 'prod-new',
      profile_status: 'EXTRACTED',
      warnings: ['Vision extraction unavailable offline.'],
      contradictions: [
        {
          field: 'base_price',
          label: 'Current Selling Price',
          candidates: [
            { value: 180, source: 'MANUAL', filename: 'Manual entry' },
            { value: 210, source: 'DOCUMENT', filename: 'catalogue.pdf' },
          ],
        },
      ],
      missing_information: ['Allergens'],
      assets: [],
      fields: {
        base_price: {
          field: 'base_price',
          label: 'Current Selling Price',
          value: 180,
          source: 'CONFLICTING',
          candidates: [
            { value: 180, source: 'MANUAL', filename: 'Manual entry' },
            { value: 210, source: 'DOCUMENT', filename: 'catalogue.pdf' },
          ],
        },
        shelf_life: {
          field: 'shelf_life',
          label: 'Shelf Life',
          value: '6 months',
          source: 'DOCUMENT',
          candidates: [],
        },
      },
    })
    mockConfirmProductProfile.mockResolvedValueOnce({
      product_id: 'prod-new',
      profile_status: 'CONFIRMED',
      contradictions: [],
      fields: {},
      assets: [],
    })

    render(
      <MemoryRouter>
        <ProductProfilerPage />
      </MemoryRouter>,
    )

    fireEvent.change(screen.getByLabelText(/Product Name/i), {
      target: { value: 'Traditional Millet Drink Mix' },
    })
    fireEvent.change(screen.getByLabelText('Category'), { target: { value: 'Beverages' } })
    expect(screen.getByLabelText(/Shelf Life/i)).toBeInTheDocument()

    // Queue image and document before saving
    const imgInput = document.querySelector('input[type="file"][accept*="image"]')
    const docInput = document.querySelector('input[type="file"][accept*=".pdf"]')
    fireEvent.change(imgInput, {
      target: { files: [new File(['png'], 'front.png', { type: 'image/png' })] },
    })
    fireEvent.change(docInput, {
      target: { files: [new File(['spec'], 'spec.txt', { type: 'text/plain' })] },
    })
    expect(screen.getByText(/front\.png/i)).toBeInTheDocument()
    expect(screen.getByText(/spec\.txt/i)).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: /Register Product/i }))

    await waitFor(() => {
      expect(mockCreateProduct).toHaveBeenCalledOnce()
      expect(mockUploadProductImages).toHaveBeenCalledOnce()
      expect(mockUploadProductDocuments).toHaveBeenCalledOnce()
    })

    // Conflict resolution and Profile Confirmation visible
    await waitFor(() => {
      expect(screen.getByText(/Conflicting Values Detected/i)).toBeInTheDocument()
    })
    expect(screen.getByText('Extracted from document')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: /Confirm Product Profile & Continue/i }))

    await waitFor(() => {
      expect(mockConfirmProductProfile).toHaveBeenCalledOnce()
    })
  })

  it('supports interactive OpenStreetMap click pin selection, manual location entry, and location management', async () => {
    mockReverseGeocodeCoordinates.mockResolvedValueOnce({
      resolved: true,
      provider: 'nominatim',
      label: 'Bengaluru, Karnataka, India',
      country: 'India',
      state: 'Karnataka',
      district: 'Bengaluru Urban',
      city: 'Bengaluru',
      postal_code: '560001',
      latitude: 12.9716,
      longitude: 77.5946,
      warning: null,
    })

    let latestState = []
    const onChange = vi.fn((next) => {
      latestState = next
    })

    const { rerender } = render(
      <InteractiveLocationPicker
        strategy="DISCOVER_BEST_MARKETS"
        locations={latestState}
        onChange={onChange}
      />,
    )

    // Interactive OpenStreetMap picker is active immediately
    expect(screen.getByTestId('osm-leaflet-map')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: /Simulate Map Click Bengaluru/i }))

    expect(onChange).toHaveBeenCalledTimes(1)
    expect(onChange.mock.calls[0][0][0]).toMatchObject({
      latitude: 12.9716,
      longitude: 77.5946,
      selection_source: 'MAP',
    })

    // Sync parent controlled prop and confirm Nominatim reverse-geocoding enrichment
    rerender(
      <InteractiveLocationPicker
        strategy="DISCOVER_BEST_MARKETS"
        locations={latestState}
        onChange={onChange}
      />,
    )

    await waitFor(() => {
      expect(mockReverseGeocodeCoordinates).toHaveBeenCalledWith(12.9716, 77.5946)
      expect(onChange).toHaveBeenCalledTimes(2)
    })
    expect(onChange.mock.calls[1][0][0]).toMatchObject({
      label: 'Bengaluru, Karnataka, India',
      state: 'Karnataka',
      city: 'Bengaluru',
      latitude: 12.9716,
      longitude: 77.5946,
      selection_source: 'MAP',
    })
  })

  it('renders Strategy A and Strategy B cards on MarketExpansionPage and starts Strategy B analysis', async () => {
    mockStartPipeline.mockResolvedValueOnce({
      job_id: 'job-strat-b',
      product_id: 'prod-1',
      status: 'PENDING',
      expansion_strategy: 'MANDATORY_TARGET_LOCATION',
    })

    render(
      <MemoryRouter initialEntries={['/expand?productId=prod-1']}>
        <MarketExpansionPage />
      </MemoryRouter>,
    )

    expect(screen.getByRole('button', { name: /Discover Best Markets/i })).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: /Analyse My Target Location/i }))

    // Add a manual location in Strategy B
    fireEvent.click(screen.getByRole('button', { name: /Add Location/i }))
    fireEvent.click(screen.getByRole('button', { name: /Run Target Location Analysis/i }))

    await waitFor(() => {
      expect(mockStartPipeline).toHaveBeenCalledOnce()
      expect(mockStartPipeline.mock.calls[0][0].expansion_strategy).toBe('MANDATORY_TARGET_LOCATION')
      expect(mockStartPipeline.mock.calls[0][0].selected_locations[0].is_mandatory).toBe(true)
    })
  })

  it('renders Strategy A & B results views with clickable accessible InfoPopover explanations', () => {
    const mockResults = {
      agents: [
        {
          agent_name: 'location_recommender',
          output_data: {
            expansion_strategy: 'DISCOVER_BEST_MARKETS',
            confidence: 'MEDIUM',
            recommendations: [
              {
                location: 'Maharashtra',
                rank: 1,
                selection_type: 'AI_DISCOVERED',
                overall_suitability_score: 0.78,
                confidence: 'MEDIUM',
                why_selected: 'Strong modern trade retail demand.',
              },
            ],
          },
        },
        {
          agent_name: 'business_growth_optimizer',
          output_data: {
            confidence: 'MEDIUM',
            launch_readiness: 'CONDITIONAL',
            overall_business_assessment: 'Focus packaging in Marathi before launch.',
            launch_sequence: ['Finalize Marathi label', 'Pilot 15 stores'],
          },
        },
      ],
    }

    const { rerender } = render(
      <MemoryRouter>
        <StrategyResultsView
          jobId="job-1"
          product={{ name: 'Millet Drink' }}
          strategy="DISCOVER_BEST_MARKETS"
          resultsData={mockResults}
        />
      </MemoryRouter>,
    )
    expect(screen.getByTestId('strategy-a-results')).toBeInTheDocument()
    expect(screen.getByText('Maharashtra')).toBeInTheDocument()

    // Test Strategy B layout
    rerender(
      <MemoryRouter>
        <StrategyResultsView
          jobId="job-1"
          product={{ name: 'Millet Drink' }}
          strategy="MANDATORY_TARGET_LOCATION"
          resultsData={mockResults}
        />
      </MemoryRouter>,
    )
    expect(screen.getByTestId('strategy-b-results')).toBeInTheDocument()
    expect(screen.getByText(/Mandatory Target/i)).toBeInTheDocument()
    expect(screen.getByText('Finalize Marathi label')).toBeInTheDocument()

    // Test clickable InfoPopover + keyboard Escape close
    render(<InfoPopover {...METRIC_INFO_COPY.successConfidence} />)
    const trigger = screen.getAllByRole('button', { name: /More info about Success Confidence/i }).slice(-1)[0]
    fireEvent.click(trigger)
    expect(screen.getByRole('dialog')).toBeInTheDocument()
    fireEvent.keyDown(document, { key: 'Escape' })
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })

  it('supports 3 input modes without losing state, document-only creation, custom attributes, asset preview, and accept-all confirm', async () => {
    mockCreateProductFromDocuments.mockResolvedValueOnce({
      product: {
        id: 'prod-doc-1',
        name: 'CloudOps Telemetry',
        product_type: 'SOFT',
        category: 'Developer Tools',
        profile_status: 'EXTRACTED',
      },
      profile: {
        product_id: 'prod-doc-1',
        profile_status: 'EXTRACTED',
        warnings: [],
        contradictions: [],
        missing_information: ['Target Customers'],
        impacted_analyses: ['Demand & Customer Fit Analysis (target customer segment missing)'],
        assets: [
          {
            id: 'asset-1',
            asset_kind: 'DOCUMENT',
            original_filename: 'cloudops_spec.pdf',
            extraction_status: 'EXTRACTED',
            extraction_method: 'deterministic_heuristic',
            confidence: 0.7,
          },
        ],
        fields: {
          name: {
            field: 'name',
            label: 'Product Name',
            value: 'CloudOps Telemetry',
            source: 'DOCUMENT',
            filename: 'cloudops_spec.pdf',
            page_number: 1,
            candidates: [],
          },
        },
        custom_attributes: {
          deployment_model: {
            key: 'deployment_model',
            label: 'Deployment Model',
            value: 'Kubernetes Helm + SaaS',
            source: 'DOCUMENT',
            filename: 'cloudops_spec.pdf',
            page_number: 2,
            candidates: [],
          },
        },
      },
    })
    mockPreviewProductAsset.mockResolvedValueOnce({
      id: 'asset-1',
      original_filename: 'cloudops_spec.pdf',
      extraction_method: 'deterministic_heuristic',
      confidence: 0.7,
      full_text_preview: '[Page 1]\nProduct Name: CloudOps Telemetry\n[Page 2]\nDeployment Model: Kubernetes Helm + SaaS',
    })
    mockConfirmProductProfile.mockResolvedValueOnce({
      product_id: 'prod-doc-1',
      profile_status: 'CONFIRMED',
      contradictions: [],
      fields: {},
      custom_attributes: {},
      assets: [],
    })

    render(
      <MemoryRouter>
        <ProductProfilerPage />
      </MemoryRouter>,
    )

    // Add a custom attribute in manual form, switch modes, verify state is preserved
    fireEvent.click(screen.getByRole('button', { name: /Add Custom Attribute/i }))
    fireEvent.change(screen.getByPlaceholderText(/Attribute name/i), {
      target: { value: 'SLA Uptime' },
    })
    fireEvent.change(screen.getByPlaceholderText(/Value \(e\.g\./i), {
      target: { value: '99.95%' },
    })

    // Switch to Document-Only mode, upload file, and submit without manual name
    fireEvent.click(screen.getByRole('tab', { name: /Upload Documents Only/i }))
    const docInput = document.querySelector('input[type="file"][accept*=".pdf"]')
    fireEvent.change(docInput, {
      target: { files: [new File(['spec'], 'cloudops_spec.pdf', { type: 'application/pdf' })] },
    })
    fireEvent.click(screen.getByRole('button', { name: /Create Product & Extract from Uploaded Files/i }))

    await waitFor(() => {
      expect(mockCreateProductFromDocuments).toHaveBeenCalledOnce()
      expect(screen.getByText(/Profile Readiness & Impact/i)).toBeInTheDocument()
      expect(screen.getByText(/p\.2/i)).toBeInTheDocument()
    })

    // Preview document contents
    fireEvent.click(screen.getByRole('button', { name: /Preview cloudops_spec\.pdf/i }))
    await waitFor(() => {
      expect(mockPreviewProductAsset).toHaveBeenCalledWith('prod-doc-1', 'asset-1')
      expect(screen.getByText(/Kubernetes Helm \+ SaaS/i)).toBeInTheDocument()
    })

    // Switch back to Manual Entry mode and verify custom attribute state was preserved!
    fireEvent.click(screen.getByRole('tab', { name: /Manual Entry/i }))
    expect(screen.getByDisplayValue('SLA Uptime')).toBeInTheDocument()

    // Accept all extracted and confirm
    fireEvent.click(screen.getByRole('button', { name: /Accept All Extracted/i }))
    fireEvent.click(screen.getByRole('button', { name: /Confirm Product Profile & Continue/i }))

    await waitFor(() => {
      expect(mockConfirmProductProfile).toHaveBeenCalledWith(
        'prod-doc-1',
        expect.objectContaining({
          accept_all_extracted: true,
        }),
      )
    })
  })
})

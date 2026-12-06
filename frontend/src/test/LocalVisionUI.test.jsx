import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import { ProductProfilerPage } from '../pages/ProductProfilerPage'
import * as endpoints from '../api/endpoints'

vi.mock('../context/WorkspaceContext', () => ({
  useWorkspace: () => ({
    products: [
      {
        id: 'prod-1',
        name: 'Chinese Marble Statue',
        product_type: 'HARD',
        category: 'Handcrafted & Art',
        profile_status: 'EXTRACTED',
      },
    ],
    registerProduct: vi.fn(),
    addToast: vi.fn(),
  }),
}))

vi.mock('../context/AuthContext', () => ({
  useOptionalAuth: () => ({ user: { id: 'u-1', email: 'u@example.com' } }),
}))

describe('Local Vision AI Image Intelligence UI', () => {
  it('displays counts, model, provider, status, unverified observations, and document discrepancies', async () => {
    vi.spyOn(endpoints, 'getProductProfile').mockResolvedValue({
      product_id: 'prod-1',
      profile_status: 'EXTRACTED',
      fields: {
        name: { field: 'name', label: 'Product Name', value: 'Chinese Marble Statue', source: 'DOCUMENT' },
      },
      custom_attributes: {},
      missing_information: [],
      warnings: [],
      contradictions: [],
      impacted_analyses: [],
      assets: [{ id: 'img-1', asset_kind: 'IMAGE', original_filename: '18view.png', extraction_status: 'EXTRACTED', role_or_category: 'reference' }],
      image_intelligence: {
        uploaded_images_count: 1,
        views_detected: 18,
        views_succeeded: 17,
        views_partially_analyzed: 1,
        views_failed: 1,
        selected_vision_model: 'qwen3-vl:2b',
        processing_provider: 'ollama',
        processing_status: 'PARTIAL_ANALYSIS',
        visually_observed_attributes: ['Light grey-white marble-like standing figure'],
        unverified_observations: ['Possibly architectural garden piece (appearance only)'],
        document_discrepancies: [
          {
            dimension: 'materials_vs_visual_appearance',
            clarification: 'Confirm natural marble vs composite finish.',
          },
        ],
        visual_limitations: ['Exact weight cannot be verified from photo.'],
      },
    })

    render(
      <MemoryRouter>
        <ProductProfilerPage />
      </MemoryRouter>,
    )

    fireEvent.click(screen.getByRole('button', { name: /Chinese Marble Statue/i }))

    await waitFor(() => {
      expect(screen.getByTestId('image-intelligence-panel')).toBeInTheDocument()
    })
    expect(screen.getByText(/qwen3-vl:2b/i)).toBeInTheDocument()
    expect(screen.getByText(/ollama/i)).toBeInTheDocument()
    expect(screen.getByText(/PARTIAL ANALYSIS/i)).toBeInTheDocument()
    expect(screen.getByText('18')).toBeInTheDocument()
    expect(screen.getByText('17')).toBeInTheDocument()
    expect(screen.getByText(/Possibly architectural garden piece/i)).toBeInTheDocument()
    expect(screen.getByText(/Confirm natural marble vs composite finish/i)).toBeInTheDocument()
  })
})

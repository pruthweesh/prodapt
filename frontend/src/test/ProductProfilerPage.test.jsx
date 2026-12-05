import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'

// Mock WorkspaceContext
vi.mock('../context/WorkspaceContext', () => ({
  useWorkspace: () => ({
    registerProduct: vi.fn(),
    addToast: vi.fn(),
  }),
  WorkspaceProvider: ({ children }) => children,
}))

// Mock endpoints
const mockCreateProduct = vi.fn()
const mockRunProductProfiler = vi.fn()

vi.mock('../api/endpoints', () => ({
  createProduct: (...args) => mockCreateProduct(...args),
  runProductProfiler: (...args) => mockRunProductProfiler(...args),
}))

import { ProductProfilerPage } from '../pages/ProductProfilerPage'

function renderPage() {
  return render(
    <MemoryRouter>
      <ProductProfilerPage />
    </MemoryRouter>,
  )
}

describe('ProductProfilerPage', () => {
  beforeEach(() => {
    mockCreateProduct.mockReset()
    mockRunProductProfiler.mockReset()
  })

  it('renders all required form fields', () => {
    renderPage()
    expect(screen.getByLabelText(/Product Name/i)).toBeInTheDocument()
    // Category and Subcategory share regex; use exact label text
    expect(screen.getByLabelText('Category')).toBeInTheDocument()
    expect(screen.getByLabelText(/Base Price/i)).toBeInTheDocument()
    expect(screen.getByLabelText(/Currency/i)).toBeInTheDocument()
    expect(screen.getByLabelText(/Description/i)).toBeInTheDocument()
  })

  it('renders three product type buttons (HARD, SOFT, IDEA)', () => {
    renderPage()
    expect(screen.getByText(/Hard Product/i)).toBeInTheDocument()
    expect(screen.getByText(/Soft Product/i)).toBeInTheDocument()
    expect(screen.getByText(/Idea Stage/i)).toBeInTheDocument()
  })

  it('shows validation error when name is empty on submit', async () => {
    renderPage()
    const submitBtn = screen.getByRole('button', { name: /Register Product/i })
    fireEvent.click(submitBtn)
    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent('Product name is required.')
    })
    // createProduct must NOT have been called
    expect(mockCreateProduct).not.toHaveBeenCalled()
  })

  it('calls createProduct with correct payload on valid submit', async () => {
    const mockProduct = {
      id: 'test-uuid-123',
      name: 'Test Millet Biscuits',
      product_type: 'HARD',
      base_price: null,
      currency: 'INR',
    }
    mockCreateProduct.mockResolvedValueOnce(mockProduct)

    renderPage()
    fireEvent.change(screen.getByLabelText(/Product Name/i), {
      target: { value: 'Test Millet Biscuits' },
    })
    fireEvent.click(screen.getByRole('button', { name: /Register Product/i }))

    await waitFor(() => {
      expect(mockCreateProduct).toHaveBeenCalledOnce()
      const payload = mockCreateProduct.mock.calls[0][0]
      expect(payload.name).toBe('Test Millet Biscuits')
      expect(payload.product_type).toBe('HARD')
    })
  })

  it('preserves form input when API returns an error', async () => {
    mockCreateProduct.mockRejectedValueOnce(new Error('Server error'))

    renderPage()
    const nameInput = screen.getByLabelText(/Product Name/i)
    fireEvent.change(nameInput, { target: { value: 'My Product' } })
    fireEvent.click(screen.getByRole('button', { name: /Register Product/i }))

    await waitFor(() => {
      // Error banner appears
      expect(screen.getByRole('alert')).toBeInTheDocument()
    })
    // Input value preserved
    expect(screen.getByLabelText(/Product Name/i)).toHaveValue('My Product')
  })

  it('shows registered product card after successful registration', async () => {
    const mockProduct = {
      id: 'abc-123',
      name: 'Ragi Biscuits',
      product_type: 'HARD',
      base_price: 45,
      currency: 'INR',
      category: 'Packaged Food',
    }
    mockCreateProduct.mockResolvedValueOnce(mockProduct)

    renderPage()
    fireEvent.change(screen.getByLabelText(/Product Name/i), {
      target: { value: 'Ragi Biscuits' },
    })
    fireEvent.click(screen.getByRole('button', { name: /Register Product/i }))

    await waitFor(() => {
      expect(screen.getByText('Ragi Biscuits')).toBeInTheDocument()
      expect(screen.getByText(/Run Product Profiler/i)).toBeInTheDocument()
    })
  })
})

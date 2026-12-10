import { describe, it, expect, vi } from 'vitest'
import { normalizeAxiosError, extractErrorMessage, ApiError, resolveApiBaseUrl } from '../api/client'

// Helper to build a fake axios error shape
function makeAxiosError({ status, data, code } = {}) {
  const error = new Error('Request failed')
  error.isAxiosError = true
  if (status !== undefined) {
    error.response = { status, data: data || {} }
  }
  if (code) error.code = code
  return error
}

// Mock axios.isAxiosError so our helper errors are recognised
vi.mock('axios', async (importOriginal) => {
  const actual = await importOriginal()
  return {
    ...actual,
    isAxiosError: (err) => Boolean(err.isAxiosError),
  }
})

describe('normalizeAxiosError', () => {
  it('returns NETWORK_ERROR when no response', () => {
    const err = makeAxiosError()
    const result = normalizeAxiosError(err)
    expect(result).toBeInstanceOf(ApiError)
    expect(result.code).toBe('NETWORK_ERROR')
    expect(result.message).toMatch(/backend/)
  })

  it('returns TIMEOUT for ECONNABORTED', () => {
    const err = makeAxiosError({ code: 'ECONNABORTED' })
    const result = normalizeAxiosError(err)
    expect(result.code).toBe('TIMEOUT')
    expect(result.message).toMatch(/timed out/)
  })

  it('handles 404 status', () => {
    const err = makeAxiosError({ status: 404, data: { detail: 'Product not found' } })
    const result = normalizeAxiosError(err)
    expect(result.status).toBe(404)
    expect(result.message.toLowerCase()).toContain('not found')
  })

  it('handles 409 conflict', () => {
    const err = makeAxiosError({ status: 409, data: { detail: 'Duplicate product name.' } })
    const result = normalizeAxiosError(err)
    expect(result.status).toBe(409)
    expect(result.message).toContain('Duplicate product name.')
  })

  it('handles 422 with array detail — joins field messages', () => {
    const err = makeAxiosError({
      status: 422,
      data: {
        detail: [
          { loc: ['body', 'name'], msg: 'field required' },
          { loc: ['body', 'product_type'], msg: 'invalid value' },
        ],
      },
    })
    const result = normalizeAxiosError(err)
    expect(result.status).toBe(422)
    expect(result.message).toContain('name')
    expect(result.message).toContain('product_type')
  })

  it('handles 422 with string detail', () => {
    const err = makeAxiosError({ status: 422, data: { detail: 'Validation error' } })
    const result = normalizeAxiosError(err)
    expect(result.message).toContain('Validation error')
  })

  it('handles 500 status', () => {
    const err = makeAxiosError({ status: 500 })
    const result = normalizeAxiosError(err)
    expect(result.status).toBe(500)
    expect(result.message).toMatch(/server error/i)
  })

  it('handles unknown status codes', () => {
    const err = makeAxiosError({ status: 418, data: {} })
    const result = normalizeAxiosError(err)
    expect(result.status).toBe(418)
    expect(result.message).toContain('418')
  })
})

describe('extractErrorMessage', () => {
  it('extracts message from ApiError', () => {
    const err = new ApiError({ message: 'custom error', status: 400 })
    expect(extractErrorMessage(err)).toBe('custom error')
  })

  it('extracts message from plain Error', () => {
    const err = new Error('plain error')
    expect(extractErrorMessage(err)).toBe('plain error')
  })

  it('returns fallback for unknown error', () => {
    expect(extractErrorMessage({})).toBe('An unexpected error occurred.')
  })
})

describe('resolveApiBaseUrl', () => {
  it('forces same-origin on vercel.app when configured URL points cross-site to onrender.com', () => {
    const url = resolveApiBaseUrl(
      'https://prodapt.onrender.com/',
      { hostname: 'prodapt-one.vercel.app', origin: 'https://prodapt-one.vercel.app' },
      false,
    )
    expect(url).toBe('https://prodapt-one.vercel.app')
  })

  it('defaults to window.location.origin on non-localhost hosts when env is blank', () => {
    const url = resolveApiBaseUrl('', { hostname: 'app.example.com', origin: 'https://app.example.com' }, false)
    expect(url).toBe('https://app.example.com')
  })

  it('preserves localhost backend default during local development', () => {
    const url = resolveApiBaseUrl('', { hostname: 'localhost', origin: 'http://localhost:5173' }, false)
    expect(url).toBe('http://localhost:8000')
  })
})

import { describe, it, expect } from 'vitest'
import {
  formatScore,
  formatCurrency,
  sanitizeText,
  isValidCoordinatePair,
  extractVerifiedMapMarkers,
} from '../utils/formatters'
import { validateProductForm, validateCoordinateInputs } from '../utils/validation'

// ─── formatScore ───────────────────────────────────────────────────────────────
describe('formatScore', () => {
  it('returns Unavailable for null', () => {
    expect(formatScore(null)).toBe('Unavailable')
  })
  it('returns Unavailable for undefined', () => {
    expect(formatScore(undefined)).toBe('Unavailable')
  })
  it('formats 0.75 as percent', () => {
    expect(formatScore(0.75)).toBe('75.0%')
  })
  it('formats 0 as 0.0% (not Unavailable)', () => {
    expect(formatScore(0)).toBe('0.0%')
  })
  it('formats 1 as 100.0%', () => {
    expect(formatScore(1)).toBe('100.0%')
  })
  it('returns Unavailable for NaN string', () => {
    expect(formatScore('abc')).toBe('Unavailable')
  })
})

// ─── formatCurrency ────────────────────────────────────────────────────────────
describe('formatCurrency', () => {
  it('returns Unavailable for null', () => {
    expect(formatCurrency(null)).toBe('Unavailable')
  })
  it('returns Unavailable for undefined', () => {
    expect(formatCurrency(undefined)).toBe('Unavailable')
  })
  it('returns Unavailable for empty string', () => {
    expect(formatCurrency('')).toBe('Unavailable')
  })
  it('formats a valid INR amount', () => {
    const result = formatCurrency(45, 'INR')
    expect(result).toContain('45')
  })
  it('formats 0 as a valid currency (not Unavailable)', () => {
    const result = formatCurrency(0, 'INR')
    expect(result).not.toBe('Unavailable')
    expect(result).toContain('0')
  })
})

// ─── sanitizeText ──────────────────────────────────────────────────────────────
describe('sanitizeText', () => {
  it('returns empty string for null', () => {
    expect(sanitizeText(null)).toBe('')
  })
  it('returns empty string for undefined', () => {
    expect(sanitizeText(undefined)).toBe('')
  })
  it('strips angle brackets', () => {
    const result = sanitizeText('<script>alert(1)</script>')
    expect(result).not.toContain('<')
    expect(result).not.toContain('>')
  })
  it('preserves normal text', () => {
    expect(sanitizeText('Hello World')).toBe('Hello World')
  })
  it('uses custom fallback', () => {
    expect(sanitizeText(null, 'fallback')).toBe('fallback')
  })
})

// ─── isValidCoordinatePair ────────────────────────────────────────────────────
describe('isValidCoordinatePair', () => {
  it('returns true for valid Bengaluru coords', () => {
    expect(isValidCoordinatePair(12.97, 77.59)).toBe(true)
  })
  it('returns false for null lat/lng', () => {
    expect(isValidCoordinatePair(null, null)).toBe(false)
  })
  it('returns false for out-of-range latitude', () => {
    expect(isValidCoordinatePair(91, 0)).toBe(false)
  })
  it('returns false for out-of-range longitude', () => {
    expect(isValidCoordinatePair(0, 181)).toBe(false)
  })
  it('returns false for empty strings', () => {
    expect(isValidCoordinatePair('', '')).toBe(false)
  })
  it('returns true for edge values -90/-180', () => {
    expect(isValidCoordinatePair(-90, -180)).toBe(true)
  })
  it('returns true for edge values 90/180', () => {
    expect(isValidCoordinatePair(90, 180)).toBe(true)
  })
})

// ─── extractVerifiedMapMarkers ────────────────────────────────────────────────
describe('extractVerifiedMapMarkers', () => {
  it('returns empty array when no args provided', () => {
    expect(extractVerifiedMapMarkers({})).toEqual([])
  })
  it('returns empty array when geoOutput is null', () => {
    expect(extractVerifiedMapMarkers({ geoOutput: null })).toEqual([])
  })
  it('returns empty when coordinates_available is false', () => {
    const geoOutput = {
      coordinates_available: false,
      location_identity: { latitude: 12.9, longitude: 77.5 },
    }
    expect(extractVerifiedMapMarkers({ geoOutput })).toEqual([])
  })
  it('extracts a marker when coordinates_available is true with valid coords', () => {
    const geoOutput = {
      coordinates_available: true,
      location_identity: { latitude: 12.9, longitude: 77.5, state: 'Karnataka' },
    }
    const markers = extractVerifiedMapMarkers({ geoOutput })
    expect(markers).toHaveLength(1)
    expect(markers[0].latitude).toBe(12.9)
    expect(markers[0].longitude).toBe(77.5)
    expect(markers[0].source).toBe('Geo-Intelligence Agent')
  })
  it('skips location recommendations without valid coords', () => {
    const locationOutput = {
      recommendations: [{ location: 'Karnataka', rank: 1, latitude: null, longitude: null }],
    }
    expect(extractVerifiedMapMarkers({ locationOutput })).toEqual([])
  })
  it('extracts location recommendation markers with valid coords', () => {
    const locationOutput = {
      recommendations: [
        { location: 'Karnataka', rank: 1, latitude: 15.3, longitude: 75.7, overall_suitability_score: 0.9 },
      ],
    }
    const markers = extractVerifiedMapMarkers({ locationOutput })
    expect(markers).toHaveLength(1)
    expect(markers[0].source).toBe('Location Recommender')
  })
})

// ─── validateProductForm ──────────────────────────────────────────────────────
describe('validateProductForm', () => {
  it('returns invalid when name is empty', () => {
    const result = validateProductForm({ name: '', product_type: 'HARD' })
    expect(result.valid).toBe(false)
    expect(result.errors.name).toBe('Product name is required.')
  })

  it('returns valid for a minimal correct form', () => {
    const result = validateProductForm({ name: 'Test Product', product_type: 'HARD' })
    expect(result.valid).toBe(true)
    expect(Object.keys(result.errors)).toHaveLength(0)
  })

  it('returns error when base_price is negative', () => {
    const result = validateProductForm({ name: 'Test', product_type: 'HARD', base_price: '-5' })
    expect(result.valid).toBe(false)
    expect(result.errors.base_price).toMatch(/non-negative/)
  })

  it('returns valid when base_price is 0', () => {
    const result = validateProductForm({ name: 'Test', product_type: 'HARD', base_price: '0' })
    expect(result.valid).toBe(true)
  })

  it('returns error when product_type is invalid', () => {
    const result = validateProductForm({ name: 'Test', product_type: 'INVALID' })
    expect(result.valid).toBe(false)
    expect(result.errors.product_type).toBeDefined()
  })

  it('accepts SOFT and IDEA product types', () => {
    expect(validateProductForm({ name: 'T', product_type: 'SOFT' }).valid).toBe(true)
    expect(validateProductForm({ name: 'T', product_type: 'IDEA' }).valid).toBe(true)
  })

  it('includes parsed base_price in payload', () => {
    const result = validateProductForm({ name: 'Test', product_type: 'HARD', base_price: '45.50' })
    expect(result.payload.base_price).toBe(45.5)
  })

  it('returns null base_price when field is empty', () => {
    const result = validateProductForm({ name: 'Test', product_type: 'HARD', base_price: '' })
    expect(result.payload.base_price).toBeNull()
  })
})

// ─── validateCoordinateInputs ─────────────────────────────────────────────────
describe('validateCoordinateInputs', () => {
  it('returns valid with null values when both are empty', () => {
    const result = validateCoordinateInputs('', '')
    expect(result.valid).toBe(true)
    expect(result.latitude).toBeNull()
    expect(result.longitude).toBeNull()
  })

  it('returns a valid pair for valid coordinates', () => {
    const result = validateCoordinateInputs('12.9', '77.5')
    expect(result.valid).toBe(true)
    expect(result.latitude).toBeCloseTo(12.9)
    expect(result.longitude).toBeCloseTo(77.5)
  })

  it('returns error when only latitude provided', () => {
    const result = validateCoordinateInputs('12.9', '')
    expect(result.valid).toBe(false)
    expect(result.error).toMatch(/Both/i)
  })

  it('returns error when only longitude provided', () => {
    const result = validateCoordinateInputs('', '77.5')
    expect(result.valid).toBe(false)
    expect(result.error).toMatch(/Both/i)
  })

  it('returns error for out-of-range latitude', () => {
    const result = validateCoordinateInputs('91', '77.5')
    expect(result.valid).toBe(false)
    expect(result.error).toMatch(/Latitude/)
  })

  it('returns error for out-of-range longitude', () => {
    const result = validateCoordinateInputs('12.9', '200')
    expect(result.valid).toBe(false)
    expect(result.error).toMatch(/Longitude/)
  })
})

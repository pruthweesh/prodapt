/**
 * Safe formatting, coordinate validation, readable run naming, and plain-business label helpers.
 * Clearly distinguishes unavailable data (null/undefined) from numeric zero (0).
 */

export function formatScore(value, { asPercent = true, decimals = 1 } = {}) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) {
    return 'Unavailable'
  }
  const num = Number(value)
  if (asPercent && num >= 0 && num <= 1) {
    return `${(num * 100).toFixed(decimals)}%`
  }
  return num.toFixed(decimals)
}

export function formatCurrency(amount, currency = 'INR') {
  if (amount === null || amount === undefined || amount === '') {
    return 'Unavailable'
  }
  const num = Number(amount)
  if (Number.isNaN(num)) {
    return 'Unavailable'
  }
  try {
    return new Intl.NumberFormat('en-IN', {
      style: 'currency',
      currency: currency || 'INR',
      maximumFractionDigits: 2,
    }).format(num)
  } catch {
    return `${currency || 'INR'} ${num.toFixed(2)}`
  }
}

export function formatTimestamp(isoString) {
  if (!isoString) return '—'
  const date = new Date(isoString)
  if (Number.isNaN(date.getTime())) return '—'
  return date.toLocaleString(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

export function formatShortDate(isoString) {
  if (!isoString) return ''
  const date = new Date(isoString)
  if (Number.isNaN(date.getTime())) return ''
  return date.toLocaleDateString(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
  })
}

const STRATEGY_NAME_MAP = {
  DISCOVER_BEST_MARKETS: 'Discover Best Markets',
  MANDATORY_TARGET_LOCATION: 'Mandatory Target',
}

export function formatAnalysisMethod(strategy) {
  if (!strategy) return 'Market Expansion'
  const key = String(strategy).trim().toUpperCase()
  return STRATEGY_NAME_MAP[key] || String(strategy).replace(/_/g, ' ').trim()
}

export function formatAnalysisRunName(job, productsOrMap = null) {
  if (!job) return 'Market Analysis Run'
  if (job.display_name && String(job.display_name).trim()) {
    return String(job.display_name).trim()
  }
  const metaName = job.pipeline_metadata?.display_name
  if (metaName && String(metaName).trim()) {
    return String(metaName).trim()
  }

  let productName = job.product_name || job.pipeline_metadata?.product_name || ''
  if (!productName && productsOrMap && job.product_id) {
    if (Array.isArray(productsOrMap)) {
      productName = productsOrMap.find((p) => p?.id === job.product_id)?.name || ''
    } else if (typeof productsOrMap === 'object') {
      productName = productsOrMap[job.product_id]?.name || ''
    }
  }
  const method = formatAnalysisMethod(
    job.expansion_strategy || job.pipeline_metadata?.expansion_strategy,
  )
  return `${(productName || 'Product').trim()} — ${method}`
}

export function formatRunStatusText(status) {
  const map = {
    PENDING: 'Queued',
    QUEUED: 'Queued',
    RUNNING: 'In Progress',
    COMPLETED: 'Completed',
    FAILED: 'Needs Attention',
    CANCELLED: 'Cancelled',
  }
  const key = String(status || '').toUpperCase()
  return map[key] || (status ? String(status).replace(/_/g, ' ') : 'Unknown')
}

export function formatRunSubtitle(job) {
  if (!job) return ''
  const dateStr = formatShortDate(job.created_at)
  const statusStr = formatRunStatusText(job.status)
  return [dateStr, statusStr].filter(Boolean).join(' · ')
}

const BUSINESS_TERM_MAP = {
  CANDIDATE: 'Potential option to evaluate',
  RECOMMENDED: 'Recommended',
  CONDITIONAL: 'Conditional — verify first',
  NOT_RECOMMENDED: 'Not recommended',
  UNKNOWN_DATE: 'Publication date unavailable',
  SEARCH_RESULT_ONLY: 'Based on search summary; full page not independently verified',
  PAGE_CONTENT_RETRIEVED: 'Page content reviewed',
  METADATA_VERIFIED: 'Metadata checked',
  OFFICIAL_SOURCE_MATCHED: 'Official authority source',
  DETERMINISTIC_FALLBACK: 'Standard rule-based analysis used',
  LLM_WITH_DETERMINISTIC_FALLBACK: 'AI + rule-based analysis',
  LLM_GENERATED: 'AI synthesis',
  AI_GROUNDED: 'AI synthesis grounded in evidence',
  INSUFFICIENT_EVIDENCE: 'Not enough reliable information',
  INSUFFICIENT: 'Not enough reliable information',
  AI_DISCOVERED: 'AI-suggested market',
  PREFERRED: 'Your preferred market',
  MANDATORY: 'Selected mandatory target',
  CHANGE_RECOMMENDED: 'Change recommended',
  OPTIONAL_NEEDS_VALIDATION: 'Optional improvement (validate first)',
  KEEP_AS_IS: 'Keep as it is',
  REQUIRES_HUMAN_REVIEW: 'Requires legal / expert check',
  CONDITIONAL_ON_COMPLIANCE: 'Conditional on regulatory verification',
  NEEDS_FINANCIAL_OR_EVIDENCE_DATA: 'Needs cost & market evidence',
}

export function translateTechnicalLabel(value, fallback = 'Unavailable') {
  if (value === null || value === undefined || value === '') return fallback
  const key = String(value).trim().toUpperCase()
  if (BUSINESS_TERM_MAP[key]) return BUSINESS_TERM_MAP[key]
  return String(value).replace(/_/g, ' ')
}

export function sanitizeText(value, fallback = '') {
  if (value === null || value === undefined) return fallback
  return String(value).replace(/[<>]/g, '').trim() || fallback
}

export function isValidCoordinatePair(latitude, longitude) {
  if (latitude === null || latitude === undefined || longitude === null || longitude === undefined) {
    return false
  }
  if (latitude === '' || longitude === '') return false
  const lat = Number(latitude)
  const lng = Number(longitude)
  if (!Number.isFinite(lat) || !Number.isFinite(lng)) return false
  return lat >= -90 && lat <= 90 && lng >= -180 && lng <= 180
}

/**
 * Extract verified map markers from Geo-Intelligence & Location Recommender outputs.
 * Never fabricates coordinates. Only returns markers that have valid numeric lat/lng.
 */
export function extractVerifiedMapMarkers({ geoOutput = null, locationOutput = null } = {}) {
  const markers = []

  if (geoOutput && geoOutput.coordinates_available) {
    const identity = geoOutput.location_identity || {}
    const lat = identity.latitude
    const lng = identity.longitude
    if (isValidCoordinatePair(lat, lng)) {
      markers.push({
        id: `geo-${identity.display_location || identity.state || 'primary'}`,
        title: identity.display_location || identity.city || identity.state || 'Analyzed Location',
        state: identity.state || null,
        city: identity.city || null,
        latitude: Number(lat),
        longitude: Number(lng),
        suitabilityStatus: geoOutput.suitability_status || null,
        overallScore: geoOutput.overall_geo_score ?? null,
        evidenceCoverage: geoOutput.evidence_coverage ?? null,
        confidence: geoOutput.confidence || null,
        gisProviderStatus: geoOutput.gis_provider_status || null,
        source: 'Geo-Intelligence Agent',
      })
    }
  }

  if (locationOutput && Array.isArray(locationOutput.recommendations)) {
    for (const rec of locationOutput.recommendations) {
      if (isValidCoordinatePair(rec.latitude, rec.longitude)) {
        markers.push({
          id: `rec-${rec.location}-${rec.rank}`,
          title: rec.location,
          state: rec.location,
          city: Array.isArray(rec.suggested_cities) ? rec.suggested_cities[0] : null,
          latitude: Number(rec.latitude),
          longitude: Number(rec.longitude),
          suitabilityStatus: `Rank #${rec.rank}`,
          overallScore: rec.overall_suitability_score ?? null,
          evidenceCoverage: rec.evidence_coverage ?? null,
          confidence: rec.confidence || null,
          whySelected: rec.why_selected || null,
          source: 'Location Recommender',
        })
      }
    }
  }

  return markers
}

const VALID_PRODUCT_TYPES = new Set(['HARD', 'SOFT', 'IDEA'])

/**
 * Validate product registration payload against backend ProductCreate schema.
 * Returns { valid: boolean, errors: Record<string, string>, payload: object }.
 */
export function validateProductForm(form) {
  const errors = {}
  const trimmedName = (form.name || '').trim()

  if (!trimmedName) {
    errors.name = 'Product name is required.'
  } else if (trimmedName.length > 255) {
    errors.name = 'Product name must be 255 characters or fewer.'
  }

  const productType = (form.product_type || 'HARD').toUpperCase()
  if (!VALID_PRODUCT_TYPES.has(productType)) {
    errors.product_type = 'Product type must be HARD, SOFT, or IDEA.'
  }

  if (form.category && form.category.trim().length > 120) {
    errors.category = 'Category must be 120 characters or fewer.'
  }

  if (form.subcategory && form.subcategory.trim().length > 120) {
    errors.subcategory = 'Subcategory must be 120 characters or fewer.'
  }

  let parsedPrice = null
  if (form.base_price !== '' && form.base_price !== null && form.base_price !== undefined) {
    const num = Number(form.base_price)
    if (Number.isNaN(num) || num < 0) {
      errors.base_price = 'Base price must be a non-negative number.'
    } else {
      parsedPrice = num
    }
  }

  const currency = (form.currency || 'INR').trim().toUpperCase()
  if (!currency || currency.length > 10) {
    errors.currency = 'Currency code must be 1 to 10 characters.'
  }

  const parseList = (raw) => {
    if (Array.isArray(raw)) {
      return raw.map((s) => String(s).trim()).filter(Boolean)
    }
    if (typeof raw === 'string') {
      return raw
        .split(',')
        .map((s) => s.trim())
        .filter(Boolean)
    }
    return []
  }

  const ingredients = parseList(form.ingredients_or_materials)
  const markets = parseList(form.current_markets)

  const extraMeta = {}
  const metaKeys = [
    'package_size',
    'production_cost',
    'distribution_model',
    'sales_channels',
    'target_customers',
    'market_positioning',
    'ingredient_proportions',
    'nutritional_info',
    'shelf_life',
    'storage_conditions',
    'manufacturing_info',
    'packaging_materials',
  ]
  for (const mk of metaKeys) {
    const val = form[mk]
    if (val !== undefined && val !== null && String(val).trim() !== '') {
      extraMeta[mk] = mk === 'production_cost' ? Number(val) : String(val).trim()
    }
  }
  const metaListKeys = ['competitors', 'allergens', 'certifications', 'dietary_attributes']
  for (const mlk of metaListKeys) {
    const parsed = parseList(form[mlk])
    if (parsed.length > 0) {
      extraMeta[mlk] = parsed
    }
  }

  if (Array.isArray(form.custom_attributes)) {
    const customMap = {}
    for (const item of form.custom_attributes) {
      const k = String(item?.name ?? item?.key ?? '').trim()
      const v = String(item?.value ?? '').trim()
      if (k && v) {
        const normKey = k.toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^_+|_+$/g, '')
        if (normKey) customMap[normKey] = v
      }
    }
    if (Object.keys(customMap).length > 0) {
      extraMeta.custom_attributes = customMap
    }
  } else if (form.custom_attributes && typeof form.custom_attributes === 'object') {
    const customMap = {}
    for (const [k, v] of Object.entries(form.custom_attributes)) {
      const ck = String(k).trim()
      const cv = String(v ?? '').trim()
      if (ck && cv) customMap[ck] = cv
    }
    if (Object.keys(customMap).length > 0) {
      extraMeta.custom_attributes = customMap
    }
  }

  const payload = {
    name: trimmedName,
    brand_name: form.brand_name?.trim() || null,
    product_type: productType,
    category: form.category?.trim() || null,
    subcategory: form.subcategory?.trim() || null,
    description: form.description?.trim() || null,
    base_price: parsedPrice,
    currency,
    ingredients_or_materials: ingredients.length > 0 ? ingredients : null,
    current_markets: markets.length > 0 ? markets : null,
  }
  if (Object.keys(extraMeta).length > 0) {
    payload.product_metadata = extraMeta
  }

  return {
    valid: Object.keys(errors).length === 0,
    errors,
    payload,
  }
}

export function validateCoordinateInputs(latitude, longitude) {
  const hasLat = latitude !== '' && latitude !== null && latitude !== undefined
  const hasLng = longitude !== '' && longitude !== null && longitude !== undefined

  if (!hasLat && !hasLng) {
    return { valid: true, latitude: null, longitude: null, error: null }
  }
  if (hasLat !== hasLng) {
    return {
      valid: false,
      latitude: null,
      longitude: null,
      error: 'Both latitude and longitude must be provided together.',
    }
  }
  const lat = Number(latitude)
  const lng = Number(longitude)
  if (!Number.isFinite(lat) || lat < -90 || lat > 90) {
    return {
      valid: false,
      latitude: null,
      longitude: null,
      error: 'Latitude must be between -90 and 90.',
    }
  }
  if (!Number.isFinite(lng) || lng < -180 || lng > 180) {
    return {
      valid: false,
      latitude: null,
      longitude: null,
      error: 'Longitude must be between -180 and 180.',
    }
  }
  return { valid: true, latitude: lat, longitude: lng, error: null }
}

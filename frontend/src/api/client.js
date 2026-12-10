import axios from 'axios'

export function resolveApiBaseUrl(
  configuredUrl = import.meta.env.VITE_API_BASE_URL || import.meta.env.VITE_API_URL || '',
  locationObj = typeof window !== 'undefined' ? window.location : null,
  forceDirect = import.meta.env.VITE_DIRECT_API === 'true',
) {
  const cleaned = String(configuredUrl || '').trim().replace(/\/+$/, '')
  const host = String(locationObj?.hostname || '').toLowerCase()
  const origin = String(locationObj?.origin || '').replace(/\/+$/, '')
  const isLocalHost = !host || host === 'localhost' || host === '127.0.0.1'

  if (!isLocalHost && origin) {
    // On Vercel (using vercel.json /api/* rewrites), cross-origin *.onrender.com breaks SameSite=Lax cookies & CSRF checks
    if (host.endsWith('.vercel.app') && !forceDirect) {
      if (!cleaned || /^https?:\/\/[^/]+\.onrender\.com$/i.test(cleaned)) {
        return origin
      }
    }
    if (!cleaned) {
      return origin
    }
  }
  return (cleaned || 'http://localhost:8000').replace(/\/+$/, '')
}

export const API_BASE_URL = resolveApiBaseUrl()

export class ApiError extends Error {
  constructor({ message, status = 0, code = 'UNKNOWN_ERROR', details = null }) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.details = details
  }
}

export function extractErrorMessage(error) {
  if (error instanceof ApiError) {
    return error.message
  }
  if (axios.isAxiosError(error)) {
    return normalizeAxiosError(error).message
  }
  if (error instanceof Error) {
    return error.message
  }
  return 'An unexpected error occurred.'
}

export function normalizeAxiosError(error) {
  if (!error.response) {
    if (error.code === 'ECONNABORTED') {
      return new ApiError({
        message: 'The request timed out. Please verify the backend service is responsive.',
        status: 0,
        code: 'TIMEOUT',
      })
    }
    return new ApiError({
      message: 'Unable to reach the Prodapt backend API. Check that the server is running.',
      status: 0,
      code: 'NETWORK_ERROR',
    })
  }

  const { status, data } = error.response
  const detail = data?.detail

  let detailMessage = null
  if (typeof detail === 'string' && detail.trim()) {
    detailMessage = detail.trim()
  } else if (Array.isArray(detail) && detail.length > 0) {
    detailMessage = detail
      .map((item) => {
        const loc = Array.isArray(item.loc) ? item.loc.slice(1).join('.') : ''
        return loc ? `${loc}: ${item.msg}` : item.msg
      })
      .filter(Boolean)
      .join('; ')
  }

  const statusMessages = {
    400: detailMessage || 'Invalid request payload.',
    401: 'Authentication required to access this resource.',
    403: 'You do not have permission to perform this action.',
    404: detailMessage || 'The requested resource was not found.',
    409: detailMessage || 'Action conflicts with the current resource state.',
    422: detailMessage || 'Validation failed. Please review your input fields.',
    429: 'Too many requests. Please wait a moment before retrying.',
    500: 'Internal server error occurred while processing the request.',
  }

  const message =
    statusMessages[status] ||
    detailMessage ||
    `Request failed with status ${status}.`

  return new ApiError({
    message,
    status,
    code: `HTTP_${status}`,
    details: Array.isArray(detail) ? detail : null,
  })
}

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000,
  withCredentials: true,
  headers: {
    'Content-Type': 'application/json',
  },
})

apiClient.interceptors.request.use((config) => {
  if (typeof FormData !== 'undefined' && config.data instanceof FormData && config.headers) {
    if (typeof config.headers.delete === 'function') {
      config.headers.delete('Content-Type')
    } else {
      delete config.headers['Content-Type']
      delete config.headers['content-type']
    }
  }
  return config
})

let inflightRefreshPromise = null
const AUTH_SKIP_REFRESH_PATHS = [
  '/api/auth/login',
  '/api/auth/register',
  '/api/auth/refresh',
  '/api/auth/logout',
  '/api/auth/forgot-password',
  '/api/auth/reset-password',
]

export async function refreshAuthCookies() {
  if (!inflightRefreshPromise) {
    inflightRefreshPromise = axios
      .post(`${API_BASE_URL}/api/auth/refresh`, {}, { withCredentials: true, timeout: 10000 })
      .finally(() => {
        inflightRefreshPromise = null
      })
  }
  return inflightRefreshPromise
}

apiClient.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error?.config
    const status = error?.response?.status
    const requestUrl = String(originalRequest?.url || '')
    const skipRefresh = AUTH_SKIP_REFRESH_PATHS.some((path) => requestUrl.includes(path))

    if (status === 401 && originalRequest && !originalRequest._retry && !skipRefresh) {
      originalRequest._retry = true
      try {
        await refreshAuthCookies()
        return apiClient.request(originalRequest)
      } catch {
        if (typeof window !== 'undefined' && !requestUrl.includes('/api/auth/me')) {
          window.dispatchEvent(new CustomEvent('prodapt:auth-expired'))
        }
        return Promise.reject(normalizeAxiosError(error))
      }
    }
    return Promise.reject(normalizeAxiosError(error))
  },
)

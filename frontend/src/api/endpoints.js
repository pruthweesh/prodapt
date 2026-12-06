import { API_BASE_URL, ApiError, apiClient, refreshAuthCookies } from './client'

export async function checkApiHealth() {
  const { data } = await apiClient.get('/api/health', { timeout: 5000 })
  return data
}

export async function getServiceHealth() {
  const { data } = await apiClient.get('/api/health/services', { timeout: 5000 })
  return data
}

// ---------------------------------------------------------------------------
// Authentication, Profile, Settings & Public Contact
// ---------------------------------------------------------------------------

export async function registerUser(payload) {
  const { data } = await apiClient.post('/api/auth/register', payload)
  return data
}

export async function loginUser(payload) {
  const { data } = await apiClient.post('/api/auth/login', payload)
  return data
}

export async function logoutUser() {
  await apiClient.post('/api/auth/logout')
}

export async function refreshSession() {
  const { data } = await apiClient.post('/api/auth/refresh')
  return data
}

export async function getCurrentUser() {
  const { data } = await apiClient.get('/api/auth/me')
  return data
}

export async function updateProfile(payload) {
  const { data } = await apiClient.patch('/api/auth/me', payload)
  return data
}

export async function changePassword(payload) {
  const { data } = await apiClient.post('/api/auth/change-password', payload)
  return data
}

export async function getUserSettings() {
  const { data } = await apiClient.get('/api/auth/settings')
  return data
}

export async function updateUserSettings(payload) {
  const { data } = await apiClient.patch('/api/auth/settings', payload)
  return data
}

export async function forgotPassword(payload) {
  const { data } = await apiClient.post('/api/auth/forgot-password', payload)
  return data
}

export async function resetPassword(payload) {
  const { data } = await apiClient.post('/api/auth/reset-password', payload)
  return data
}

export async function submitContactInquiry(payload) {
  const { data } = await apiClient.post('/api/public/contact', payload)
  return data
}

// ---------------------------------------------------------------------------
// Products
// ---------------------------------------------------------------------------

export async function listProducts(params = {}) {
  const { data } = await apiClient.get('/api/products/', { params })
  return data
}

export async function createProduct(payload) {
  const { data } = await apiClient.post('/api/products/', payload)
  return data
}

export async function getProduct(productId) {
  const { data } = await apiClient.get(`/api/products/${encodeURIComponent(productId)}`)
  return data
}

export async function updateProduct(productId, payload) {
  const { data } = await apiClient.patch(`/api/products/${encodeURIComponent(productId)}`, payload)
  return data
}

export async function deleteProduct(productId) {
  await apiClient.delete(`/api/products/${encodeURIComponent(productId)}`)
}

// ---------------------------------------------------------------------------
// Phase 9 Pipelines
// ---------------------------------------------------------------------------

export async function listPipelines(params = {}) {
  const { data } = await apiClient.get('/api/pipelines/', { params })
  return data
}

export async function startPipeline(payload) {
  const { data } = await apiClient.post('/api/pipelines/', payload)
  return data
}

export async function getPipelineStatus(jobId) {
  const { data } = await apiClient.get(`/api/pipelines/${encodeURIComponent(jobId)}/status`)
  return data
}

export async function getPipelineResults(jobId) {
  const { data } = await apiClient.get(`/api/pipelines/${encodeURIComponent(jobId)}/results`)
  return data
}

export async function rerunPipelineAgents(jobId, payload) {
  const { data } = await apiClient.post(`/api/pipelines/${encodeURIComponent(jobId)}/rerun`, payload)
  return data
}

export async function retryPipeline(jobId, payload = { force: false }) {
  const { data } = await apiClient.post(`/api/pipelines/${encodeURIComponent(jobId)}/retry`, payload)
  return data
}

export async function cancelPipeline(jobId) {
  await apiClient.delete(`/api/pipelines/${encodeURIComponent(jobId)}`)
}

// ---------------------------------------------------------------------------
// Direct Agent Endpoints (where interactive single-agent analysis is needed)
// ---------------------------------------------------------------------------

export async function runProductProfiler(payload) {
  const { data } = await apiClient.post('/api/agents/product-profiler/analyze', payload, {
    timeout: 60000,
  })
  return data
}

export async function runLocationRecommender(payload) {
  const { data } = await apiClient.post('/api/agents/location-recommender/recommend', payload, {
    timeout: 60000,
  })
  return data
}

export async function runGeoIntelligence(payload) {
  const { data } = await apiClient.post('/api/agents/geo-intelligence/analyze', payload, {
    timeout: 60000,
  })
  return data
}

// ---------------------------------------------------------------------------
// Phase 11 Expansion Playbooks & PDF Export
// ---------------------------------------------------------------------------

export async function generatePlaybook(jobId, payload = {}) {
  const { data } = await apiClient.post(
    `/api/playbooks/pipelines/${encodeURIComponent(jobId)}/generate`,
    payload,
    { timeout: 60000 },
  )
  return data
}

export async function getPlaybookByJob(jobId) {
  const { data } = await apiClient.get(
    `/api/playbooks/pipelines/${encodeURIComponent(jobId)}`,
  )
  return data
}

export async function getPlaybook(playbookId) {
  const { data } = await apiClient.get(`/api/playbooks/${encodeURIComponent(playbookId)}`)
  return data
}

export async function listPlaybooks(params = {}) {
  const { data } = await apiClient.get('/api/playbooks/', { params })
  return data
}

export async function regeneratePlaybook(playbookId, payload = { regenerate: true }) {
  const { data } = await apiClient.post(
    `/api/playbooks/${encodeURIComponent(playbookId)}/regenerate`,
    payload,
    { timeout: 60000 },
  )
  return data
}

export async function exportPlaybookPdf(playbookId) {
  const { data } = await apiClient.post(
    `/api/playbooks/${encodeURIComponent(playbookId)}/export/pdf`,
    {},
    { timeout: 60000 },
  )
  return data
}

export async function downloadPlaybookPdf(playbookId) {
  const response = await apiClient.get(
    `/api/playbooks/${encodeURIComponent(playbookId)}/pdf`,
    { responseType: 'blob', timeout: 60000 },
  )
  return response
}

// ---------------------------------------------------------------------------
// Phase 12 AI Copilot
// ---------------------------------------------------------------------------

export async function createCopilotConversation(payload) {
  const { data } = await apiClient.post('/api/copilot/conversations', payload)
  return data
}

export async function listCopilotConversations(params = {}) {
  const { data } = await apiClient.get('/api/copilot/conversations', { params })
  return data
}

export async function getCopilotConversation(conversationId, params = {}) {
  const { data } = await apiClient.get(
    `/api/copilot/conversations/${encodeURIComponent(conversationId)}`,
    { params },
  )
  return data
}

export async function updateCopilotConversation(conversationId, payload) {
  const { data } = await apiClient.patch(
    `/api/copilot/conversations/${encodeURIComponent(conversationId)}`,
    payload,
  )
  return data
}

export async function deleteCopilotConversation(conversationId) {
  await apiClient.delete(`/api/copilot/conversations/${encodeURIComponent(conversationId)}`)
}

export async function sendCopilotMessage(conversationId, payload) {
  const { data } = await apiClient.post(
    `/api/copilot/conversations/${encodeURIComponent(conversationId)}/messages`,
    payload,
    { timeout: 60000 },
  )
  return data
}

/**
 * Stream a Copilot turn over Server-Sent Events (SSE).
 * Invokes { onStart, onDelta, onDone, onError } as events arrive.
 */
export async function streamCopilotMessage(
  conversationId,
  payload,
  { onStart, onDelta, onDone, onError, signal } = {},
) {
  const url = `${API_BASE_URL}/api/copilot/conversations/${encodeURIComponent(conversationId)}/messages/stream`
  const makeRequest = () =>
    fetch(url, {
      method: 'POST',
      credentials: 'include',
      headers: {
        'Content-Type': 'application/json',
        Accept: 'text/event-stream',
      },
      body: JSON.stringify(payload),
      signal,
    })

  let response = await makeRequest()
  if (response.status === 401) {
    try {
      await refreshAuthCookies()
      response = await makeRequest()
    } catch {
      // Keep original 401 handling below
    }
  }

  if (!response.ok) {
    let detail = `Streaming request failed with status ${response.status}.`
    try {
      const errJson = await response.json()
      if (errJson?.detail) {
        detail = typeof errJson.detail === 'string' ? errJson.detail : JSON.stringify(errJson.detail)
      }
    } catch {
      // Ignore JSON parse failures on non-JSON errors
    }
    throw new ApiError({
      message: detail,
      status: response.status,
      code: response.status === 404 ? 'STREAM_NOT_FOUND' : 'STREAM_ERROR',
    })
  }

  const processFrame = (rawFrame) => {
    const trimmed = rawFrame.trim()
    if (!trimmed) return
    let eventName = 'message'
    const dataLines = []
    for (const line of trimmed.split(/\r?\n/)) {
      if (line.startsWith('event:')) {
        eventName = line.slice(6).trim()
      } else if (line.startsWith('data:')) {
        dataLines.push(line.slice(5).trim())
      }
    }
    if (dataLines.length === 0) return
    let parsed
    try {
      parsed = JSON.parse(dataLines.join('\n'))
    } catch {
      parsed = { text: dataLines.join('\n') }
    }
    if (eventName === 'start') onStart?.(parsed)
    else if (eventName === 'delta') onDelta?.(parsed)
    else if (eventName === 'done') onDone?.(parsed)
    else if (eventName === 'error') onError?.(parsed)
  }

  if (!response.body || typeof response.body.getReader !== 'function') {
    const fullText = await response.text()
    for (const frame of fullText.split(/\r?\n\r?\n/)) {
      processFrame(frame)
    }
    return
  }

  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''

  while (true) {
    const { value, done } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    const parts = buffer.split(/\r?\n\r?\n/)
    buffer = parts.pop() || ''
    for (const frame of parts) {
      processFrame(frame)
    }
  }
  if (buffer.trim()) {
    processFrame(buffer)
  }
}

export async function getCopilotMessageCitations(messageId, params = {}) {
  const { data } = await apiClient.get(
    `/api/copilot/messages/${encodeURIComponent(messageId)}/citations`,
    { params },
  )
  return data
}

// ---------------------------------------------------------------------------
// Knowledge Bases & Document Retrieval
// ---------------------------------------------------------------------------

export async function listKnowledgeBases() {
  const { data } = await apiClient.get('/api/knowledge/bases')
  return data
}

export async function createKnowledgeBase(payload) {
  const { data } = await apiClient.post('/api/knowledge/bases', payload)
  return data
}

export async function listKnowledgeDocuments(kbId) {
  const { data } = await apiClient.get(`/api/knowledge/bases/${encodeURIComponent(kbId)}/documents`)
  return data
}

export async function uploadKnowledgeDocument(kbId, formData) {
  const { data } = await apiClient.post(
    `/api/knowledge/bases/${encodeURIComponent(kbId)}/documents/upload`,
    formData,
    {
      headers: { 'Content-Type': 'multipart/form-data' },
      timeout: 60000,
    },
  )
  return data
}

export async function searchKnowledge(payload) {
  const { data } = await apiClient.post('/api/knowledge/search', payload)
  return data
}

export async function answerKnowledge(payload) {
  const { data } = await apiClient.post('/api/knowledge/answer', payload, { timeout: 60000 })
  return data
}

// ---------------------------------------------------------------------------
// Product Multimodal Assets, Extraction Review, Profile Confirmation & Location Lookup
// ---------------------------------------------------------------------------

export async function getProductProfile(productId) {
  const { data } = await apiClient.get(`/api/products/${encodeURIComponent(productId)}/profile`)
  return data
}

export async function uploadProductImages(productId, formData) {
  const { data } = await apiClient.post(
    `/api/products/${encodeURIComponent(productId)}/assets/images`,
    formData,
    {
      headers: { 'Content-Type': 'multipart/form-data' },
      timeout: 60000,
    },
  )
  return data
}

export async function uploadProductDocuments(productId, formData) {
  const { data } = await apiClient.post(
    `/api/products/${encodeURIComponent(productId)}/assets/documents`,
    formData,
    {
      headers: { 'Content-Type': 'multipart/form-data' },
      timeout: 60000,
    },
  )
  return data
}

export function getProductAssetContentUrl(productId, assetId) {
  return `${API_BASE_URL}/api/products/${encodeURIComponent(productId)}/assets/${encodeURIComponent(assetId)}/content`
}

export async function deleteProductAsset(productId, assetId) {
  await apiClient.delete(
    `/api/products/${encodeURIComponent(productId)}/assets/${encodeURIComponent(assetId)}`,
  )
}

export async function createProductFromDocuments(formData) {
  const { data } = await apiClient.post('/api/products/from-documents', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    timeout: 90000,
  })
  return data
}

export async function previewProductAsset(productId, assetId) {
  const { data } = await apiClient.get(
    `/api/products/${encodeURIComponent(productId)}/assets/${encodeURIComponent(assetId)}/preview`,
  )
  return data
}

export async function getLocalVisionStatus() {
  const { data } = await apiClient.get('/api/products/vision/status')
  return data
}

export async function extractProductProfile(productId) {
  const { data } = await apiClient.post(
    `/api/products/${encodeURIComponent(productId)}/extract`,
    {},
    { timeout: 300000 },
  )
  return data
}

export async function reprocessProductImages(productId) {
  const { data } = await apiClient.post(
    `/api/products/${encodeURIComponent(productId)}/assets/images/reprocess`,
    {},
    { timeout: 300000 },
  )
  return data
}

export async function confirmProductProfile(productId, payload) {
  const { data } = await apiClient.post(
    `/api/products/${encodeURIComponent(productId)}/confirm`,
    payload,
  )
  return data
}

export async function searchLocations(query, limit = 10) {
  const { data } = await apiClient.get('/api/locations/search', {
    params: { q: query, limit },
  })
  return data
}

export async function reverseGeocodeCoordinates(latitude, longitude) {
  const { data } = await apiClient.post('/api/locations/reverse', { latitude, longitude })
  return data
}

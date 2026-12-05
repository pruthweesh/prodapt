import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import {
  checkApiHealth,
  getPipelineStatus,
  getProduct,
  getServiceHealth,
  listPipelines,
  listProducts,
} from '../api/endpoints'
import { useOptionalAuth } from './AuthContext'

const STORAGE_KEY = 'prodapt_workspace_v1'

function loadPersistedWorkspace() {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY)
    if (!raw) return { productIds: [], jobIds: [] }
    const parsed = JSON.parse(raw)
    return {
      productIds: Array.isArray(parsed.productIds) ? parsed.productIds : [],
      jobIds: Array.isArray(parsed.jobIds) ? parsed.jobIds : [],
    }
  } catch {
    return { productIds: [], jobIds: [] }
  }
}

function savePersistedWorkspace(productIds, jobIds) {
  try {
    window.localStorage.setItem(
      STORAGE_KEY,
      JSON.stringify({
        productIds: productIds.slice(0, 20),
        jobIds: jobIds.slice(0, 30),
      }),
    )
  } catch {
    // Ignore storage quota errors
  }
}

const WorkspaceContext = createContext(null)

export function WorkspaceProvider({ children }) {
  const auth = useOptionalAuth()
  const initial = useMemo(() => loadPersistedWorkspace(), [])
  const [productIds, setProductIds] = useState(initial.productIds)
  const [jobIds, setJobIds] = useState(initial.jobIds)
  const [productsById, setProductsById] = useState({})
  const [jobsById, setJobsById] = useState({})
  const [apiHealth, setApiHealth] = useState('loading') // 'loading' | 'ok' | 'error'
  const [serviceHealth, setServiceHealth] = useState(null)
  const [toasts, setToasts] = useState([])

  const addToast = useCallback((message, type = 'info') => {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`
    setToasts((prev) => [...prev, { id, message, type }])
    window.setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id))
    }, 5000)
  }, [])

  const dismissToast = useCallback((id) => {
    setToasts((prev) => prev.filter((t) => t.id !== id))
  }, [])

  const refreshHealth = useCallback(async () => {
    try {
      const data = await checkApiHealth()
      setApiHealth(data?.status === 'ok' ? 'ok' : 'error')
      if (typeof getServiceHealth === 'function') {
        try {
          const svc = await getServiceHealth()
          setServiceHealth(svc)
        } catch {
          // Optional endpoint failure should not mark /api/health failed
        }
      }
    } catch {
      setApiHealth('error')
    }
  }, [])

  useEffect(() => {
    refreshHealth()
  }, [refreshHealth])

  const registerProduct = useCallback((product) => {
    if (!product?.id) return
    setProductsById((prev) => ({ ...prev, [product.id]: product }))
    setProductIds((prev) => {
      if (prev[0] === product.id) return prev
      const next = [product.id, ...prev.filter((id) => id !== product.id)]
      savePersistedWorkspace(next, jobIds)
      return next
    })
  }, [jobIds])

  const registerJob = useCallback((job) => {
    const id = job?.job_id || job?.id
    if (!id) return
    setJobsById((prev) => ({ ...prev, [id]: { ...prev[id], ...job, job_id: id } }))
    setJobIds((prev) => {
      if (prev[0] === id) return prev
      const next = [id, ...prev.filter((existing) => existing !== id)]
      savePersistedWorkspace(productIds, next)
      return next
    })
  }, [productIds])

  const removeProduct = useCallback(
    (productId) => {
      if (!productId) return
      setProductsById((prev) => {
        const next = { ...prev }
        delete next[productId]
        return next
      })
      setProductIds((prev) => {
        const next = prev.filter((id) => id !== productId)
        savePersistedWorkspace(next, jobIds)
        return next
      })
    },
    [jobIds],
  )

  const hydrateWorkspace = useCallback(async () => {
    // When AuthProvider is mounted and user is unauthenticated, clear sensitive workspace state
    if (auth && !auth.loading && !auth.isAuthenticated) {
      setProductsById({})
      setJobsById({})
      setProductIds([])
      setJobIds([])
      savePersistedWorkspace([], [])
      return
    }

    if (auth?.isAuthenticated && typeof listProducts === 'function' && typeof listPipelines === 'function') {
      try {
        const [prodRes, jobRes] = await Promise.allSettled([
          listProducts({ limit: 50 }),
          listPipelines({ limit: 50 }),
        ])
        if (prodRes.status === 'fulfilled' && Array.isArray(prodRes.value?.products)) {
          const pMap = {}
          const pIds = []
          for (const p of prodRes.value.products) {
            if (p?.id) {
              pMap[p.id] = p
              pIds.push(p.id)
            }
          }
          setProductsById(pMap)
          setProductIds(pIds)
        }
        if (jobRes.status === 'fulfilled' && Array.isArray(jobRes.value?.jobs)) {
          const jMap = {}
          const jIds = []
          for (const j of jobRes.value.jobs) {
            if (j?.job_id) {
              jMap[j.job_id] = j
              jIds.push(j.job_id)
            }
          }
          setJobsById(jMap)
          setJobIds(jIds)
        }
        return
      } catch {
        // Fall through to ID-based hydration
      }
    }

    const productResults = await Promise.allSettled(
      productIds.slice(0, 10).map((id) => getProduct(id)),
    )
    const nextProducts = {}
    productResults.forEach((res) => {
      if (res.status === 'fulfilled' && res.value?.id) {
        nextProducts[res.value.id] = res.value
      }
    })
    if (Object.keys(nextProducts).length > 0) {
      setProductsById((prev) => ({ ...prev, ...nextProducts }))
    }

    const jobResults = await Promise.allSettled(
      jobIds.slice(0, 15).map((id) => getPipelineStatus(id)),
    )
    const nextJobs = {}
    jobResults.forEach((res) => {
      if (res.status === 'fulfilled' && res.value?.job_id) {
        nextJobs[res.value.job_id] = res.value
      }
    })
    if (Object.keys(nextJobs).length > 0) {
      setJobsById((prev) => ({ ...prev, ...nextJobs }))
    }
  }, [auth, productIds, jobIds])

  useEffect(() => {
    if (auth?.isAuthenticated || (auth === null && (productIds.length > 0 || jobIds.length > 0))) {
      hydrateWorkspace()
    } else if (auth && !auth.loading && !auth.isAuthenticated) {
      hydrateWorkspace()
    }
  }, [auth?.isAuthenticated, auth?.loading, productIds.length, jobIds.length])

  const products = useMemo(
    () => productIds.map((id) => productsById[id]).filter(Boolean),
    [productIds, productsById],
  )

  const jobs = useMemo(
    () => jobIds.map((id) => jobsById[id]).filter(Boolean),
    [jobIds, jobsById],
  )

  const value = useMemo(
    () => ({
      apiHealth,
      serviceHealth,
      refreshHealth,
      products,
      jobs,
      productIds,
      jobIds,
      productsById,
      jobsById,
      registerProduct,
      removeProduct,
      registerJob,
      hydrateWorkspace,
      toasts,
      addToast,
      dismissToast,
    }),
    [
      apiHealth,
      serviceHealth,
      refreshHealth,
      products,
      jobs,
      productIds,
      jobIds,
      productsById,
      jobsById,
      registerProduct,
      removeProduct,
      registerJob,
      hydrateWorkspace,
      toasts,
      addToast,
      dismissToast,
    ],
  )

  return <WorkspaceContext.Provider value={value}>{children}</WorkspaceContext.Provider>
}

export function useWorkspace() {
  const ctx = useContext(WorkspaceContext)
  if (!ctx) {
    throw new Error('useWorkspace must be used inside WorkspaceProvider')
  }
  return ctx
}

import { useCallback, useEffect, useRef, useState } from 'react'
import { extractErrorMessage } from '../api/client'
import { getPipelineResults, getPipelineStatus } from '../api/endpoints'
import { TERMINAL_JOB_STATUSES } from '../constants/agents'

/**
 * Polls pipeline status & results cleanly for an active jobId.
 * - Avoids overlapping/duplicate requests.
 * - Stops polling automatically once a terminal status is reached.
 * - Cleans up timers and mounted refs on unmount.
 */
export function usePipelinePolling(jobId, { intervalMs = 3000, onStatusUpdate = null } = {}) {
  const [statusData, setStatusData] = useState(null)
  const [resultsData, setResultsData] = useState(null)
  const [loading, setLoading] = useState(Boolean(jobId))
  const [error, setError] = useState(null)

  const mountedRef = useRef(true)
  const inFlightRef = useRef(false)
  const timerRef = useRef(null)
  const lastErrorObjRef = useRef(null)
  const onStatusUpdateRef = useRef(onStatusUpdate)

  useEffect(() => {
    onStatusUpdateRef.current = onStatusUpdate
  }, [onStatusUpdate])

  useEffect(() => {
    mountedRef.current = true
    return () => {
      mountedRef.current = false
      if (timerRef.current) {
        window.clearTimeout(timerRef.current)
        timerRef.current = null
      }
    }
  }, [])

  const fetchOnce = useCallback(async () => {
    if (!jobId || inFlightRef.current) return null
    inFlightRef.current = true
    try {
      const nextStatus = await getPipelineStatus(jobId)
      if (!mountedRef.current) return null
      setStatusData(nextStatus)
      setError(null)
      if (onStatusUpdateRef.current) {
        onStatusUpdateRef.current(nextStatus)
      }

      const nextResults = await getPipelineResults(jobId)
      if (!mountedRef.current) return null
      setResultsData(nextResults)
      setLoading(false)
      lastErrorObjRef.current = null
      return nextStatus
    } catch (err) {
      if (!mountedRef.current) return null
      lastErrorObjRef.current = err
      setError(extractErrorMessage(err))
      setLoading(false)
      return null
    } finally {
      inFlightRef.current = false
    }
  }, [jobId])

  useEffect(() => {
    if (!jobId) {
      setStatusData(null)
      setResultsData(null)
      setLoading(false)
      setError(null)
      return undefined
    }

    let cancelled = false
    let transientErrors = 0
    setLoading(true)

    const tick = async () => {
      if (cancelled) return
      const latest = await fetchOnce()
      if (cancelled || !mountedRef.current) return
      if (latest) {
        transientErrors = 0
        if (!TERMINAL_JOB_STATUSES.has(latest.status)) {
          timerRef.current = window.setTimeout(tick, intervalMs)
        }
        return
      }
      const errObj = lastErrorObjRef.current
      const st = errObj?.status
      const isNonRetryable = st === 401 || st === 403 || st === 404 || st === 422
      if (!isNonRetryable && transientErrors < 3) {
        transientErrors += 1
        timerRef.current = window.setTimeout(tick, Math.min(10000, intervalMs * 2))
      }
    }

    tick()

    return () => {
      cancelled = true
      if (timerRef.current) {
        window.clearTimeout(timerRef.current)
        timerRef.current = null
      }
    }
  }, [jobId, intervalMs, fetchOnce])

  return {
    statusData,
    resultsData,
    loading,
    error,
    refresh: fetchOnce,
  }
}

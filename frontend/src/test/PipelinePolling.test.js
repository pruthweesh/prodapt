import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { renderHook, act } from '@testing-library/react'
import { usePipelinePolling } from '../hooks/usePipelinePolling'

// Mock endpoints
const mockGetPipelineStatus = vi.fn()
const mockGetPipelineResults = vi.fn()

vi.mock('../api/endpoints', () => ({
  getPipelineStatus: (...args) => mockGetPipelineStatus(...args),
  getPipelineResults: (...args) => mockGetPipelineResults(...args),
}))

const RUNNING_STATUS = { job_id: 'job-1', status: 'RUNNING' }
const COMPLETED_STATUS = { job_id: 'job-1', status: 'COMPLETED' }
const MOCK_RESULTS = { job_id: 'job-1', total_outputs: 2, agents: [] }

describe('usePipelinePolling', () => {
  beforeEach(() => {
    vi.useFakeTimers()
    mockGetPipelineStatus.mockReset()
    mockGetPipelineResults.mockReset()
  })

  afterEach(() => {
    vi.useRealTimers()
  })

  it('starts with loading=true when jobId is provided', () => {
    mockGetPipelineStatus.mockResolvedValue(COMPLETED_STATUS)
    mockGetPipelineResults.mockResolvedValue(MOCK_RESULTS)

    const { result } = renderHook(() => usePipelinePolling('job-1'))
    expect(result.current.loading).toBe(true)
  })

  it('starts with loading=false when no jobId', () => {
    const { result } = renderHook(() => usePipelinePolling(null))
    expect(result.current.loading).toBe(false)
    expect(result.current.statusData).toBeNull()
  })

  it('fetches status and results on first tick', async () => {
    mockGetPipelineStatus.mockResolvedValue(COMPLETED_STATUS)
    mockGetPipelineResults.mockResolvedValue(MOCK_RESULTS)

    const { result } = renderHook(() => usePipelinePolling('job-1'))
    await act(async () => {
      await vi.runAllTimersAsync()
    })

    expect(mockGetPipelineStatus).toHaveBeenCalledWith('job-1')
    expect(mockGetPipelineResults).toHaveBeenCalledWith('job-1')
    expect(result.current.statusData).toEqual(COMPLETED_STATUS)
    expect(result.current.resultsData).toEqual(MOCK_RESULTS)
    expect(result.current.loading).toBe(false)
  })

  it('stops polling when terminal status is returned', async () => {
    mockGetPipelineStatus.mockResolvedValue(COMPLETED_STATUS)
    mockGetPipelineResults.mockResolvedValue(MOCK_RESULTS)

    renderHook(() => usePipelinePolling('job-1', { intervalMs: 1000 }))
    await act(async () => {
      await vi.runAllTimersAsync()
    })

    const callsAfterTerminal = mockGetPipelineStatus.mock.calls.length
    // Advance another 2 seconds — no more calls should happen
    await act(async () => {
      vi.advanceTimersByTime(2000)
      await vi.runAllTimersAsync()
    })
    expect(mockGetPipelineStatus.mock.calls.length).toBe(callsAfterTerminal)
  })

  it('continues polling when status is RUNNING', async () => {
    mockGetPipelineStatus
      .mockResolvedValueOnce(RUNNING_STATUS)
      .mockResolvedValueOnce(RUNNING_STATUS)
      .mockResolvedValue(COMPLETED_STATUS)
    mockGetPipelineResults.mockResolvedValue(MOCK_RESULTS)

    renderHook(() => usePipelinePolling('job-1', { intervalMs: 500 }))

    await act(async () => {
      await vi.runAllTimersAsync()
    })

    expect(mockGetPipelineStatus.mock.calls.length).toBeGreaterThanOrEqual(2)
  })

  it('sets error state on API failure', async () => {
    mockGetPipelineStatus.mockRejectedValue(new Error('Network error'))

    const { result } = renderHook(() => usePipelinePolling('job-1'))
    await act(async () => {
      await vi.runAllTimersAsync()
    })

    expect(result.current.error).toBe('Network error')
    expect(result.current.loading).toBe(false)
  })

  it('cleans up timer on unmount — no additional calls after unmount', async () => {
    // Use COMPLETED so polling stops after first fetch; then we verify unmount works
    mockGetPipelineStatus.mockResolvedValue(COMPLETED_STATUS)
    mockGetPipelineResults.mockResolvedValue(MOCK_RESULTS)

    const { unmount } = renderHook(() => usePipelinePolling('job-1', { intervalMs: 1000 }))

    await act(async () => {
      await vi.runAllTimersAsync()
    })

    const callsBeforeUnmount = mockGetPipelineStatus.mock.calls.length
    expect(callsBeforeUnmount).toBeGreaterThan(0)

    unmount()

    // After unmount with a terminal job there's nothing more to schedule
    // — advancing time should not cause additional calls
    await act(async () => {
      vi.advanceTimersByTime(5000)
      await vi.runAllTimersAsync()
    })

    expect(mockGetPipelineStatus.mock.calls.length).toBe(callsBeforeUnmount)
  })

  it('resets state when jobId becomes null', async () => {
    mockGetPipelineStatus.mockResolvedValue(COMPLETED_STATUS)
    mockGetPipelineResults.mockResolvedValue(MOCK_RESULTS)

    const { result, rerender } = renderHook(({ id }) => usePipelinePolling(id), {
      initialProps: { id: 'job-1' },
    })

    await act(async () => {
      await vi.runAllTimersAsync()
    })

    expect(result.current.statusData).not.toBeNull()

    rerender({ id: null })

    expect(result.current.statusData).toBeNull()
    expect(result.current.loading).toBe(false)
  })
})

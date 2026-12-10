import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import {
  Archive,
  BookOpen,
  Bot,
  ChevronDown,
  History,
  Loader2,
  MessageSquarePlus,
  MessageSquareText,
  RefreshCw,
  Send,
  Sparkles,
  Square,
  Trash2,
  User,
  X,
} from 'lucide-react'
import { extractErrorMessage } from '../api/client'
import {
  createCopilotConversation,
  deleteCopilotConversation,
  getCopilotConversation,
  listCopilotConversations,
  sendCopilotMessage,
  streamCopilotMessage,
  updateCopilotConversation,
} from '../api/endpoints'
import { Card, ErrorBanner } from '../components/common/Card'
import { MarkdownMessage } from '../components/common/MarkdownMessage'
import { StatusBadge } from '../components/common/StatusBadge'
import { EXPANDED_INDIAN_STATES } from '../constants/agents'
import { useWorkspace } from '../context/WorkspaceContext'
import { formatAnalysisRunName, formatRunSubtitle, formatTimestamp } from '../utils/formatters'

const MAX_MESSAGE_CHARS = 4000

const EXAMPLE_QUESTIONS = [
  'Analyze this product and suggest the best Indian markets.',
  'I want to launch a premium sweater brand in India.',
  'Compare Kerala and Karnataka for launching this product.',
  'What should I change in the packaging and positioning?',
]

function buildRequestId() {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID()
  }
  return `req-${Date.now()}-${Math.random().toString(36).slice(2, 9)}`
}

function CollapsibleCitations({ citations }) {
  if (!citations || citations.length === 0) return null
  return (
    <details className="mt-2.5 border-t border-[#DCE8E1] pt-2 text-xs text-[#64756D]">
      <summary className="inline-flex cursor-pointer list-none items-center gap-1.5 font-medium text-[#64756D] hover:text-[#087A5B]">
        <BookOpen className="size-3.5 text-[#087A5B]" aria-hidden="true" />
        <span>Sources ({citations.length})</span>
        <ChevronDown className="size-3.5" aria-hidden="true" />
      </summary>
      <div className="mt-2 grid gap-2 sm:grid-cols-2">
        {citations.map((cit, idx) => (
          <div
            key={cit.citation_id || cit.citation_key || `${cit.source_title}-${idx}`}
            className="rounded-lg border border-[#DCE8E1] bg-white p-2.5 text-xs text-[#172923]"
          >
            <div className="flex flex-wrap items-center justify-between gap-1">
              <span className="font-semibold text-[#07372F]">{cit.source_title}</span>
              <div className="flex flex-wrap items-center gap-1">
                {cit.quality_label && (
                  <span className="rounded bg-amber-50 border border-amber-200 px-1.5 py-0.5 text-[10px] font-semibold text-amber-800">
                    Quality: {cit.quality_label}
                  </span>
                )}
                {cit.knowledge_type && (
                  <span className="rounded bg-[#E8F5EF] px-1.5 py-0.5 text-[10px] font-semibold text-[#064B3C]">
                    {cit.knowledge_type}
                  </span>
                )}
              </div>
            </div>
            {(cit.publisher || cit.authority_category || cit.freshness_status || cit.section_title || cit.page_number) && (
              <div className="mt-0.5 text-[11px] text-slate-500">
                {[
                  cit.publisher,
                  cit.authority_category ? String(cit.authority_category).replace(/_/g, ' ') : null,
                  cit.freshness_status ? String(cit.freshness_status).replace(/_/g, ' ') : null,
                  cit.verification_state ? String(cit.verification_state).replace(/_/g, ' ') : null,
                  cit.section_title,
                  cit.page_number ? `p. ${cit.page_number}` : null,
                ]
                  .filter(Boolean)
                  .join(' · ')}
              </div>
            )}
            {Array.isArray(cit.limitations) && cit.limitations.length > 0 && (
              <div className="mt-0.5 text-[10px] text-amber-800">
                {cit.limitations[0]}
              </div>
            )}
            {cit.excerpt && (
              <p className="mt-1 line-clamp-3 text-[11px] italic text-slate-600">
                &ldquo;{cit.excerpt}&rdquo;
              </p>
            )}
            {cit.source_url && (
              <a
                href={cit.source_url}
                target="_blank"
                rel="noreferrer"
                className="mt-1 inline-block text-[11px] font-medium text-[#087A5B] hover:underline"
              >
                View reference
              </a>
            )}
          </div>
        ))}
      </div>
    </details>
  )
}

function MessageBubble({ message }) {
  const isUser = message.role === 'USER'
  const isStreamingEmpty = !isUser && message.isStreaming && !message.content

  return (
    <div className={`flex gap-3 animate-fade-up ${isUser ? 'justify-end' : 'justify-start'}`}>
      {!isUser && (
        <div className="flex size-8 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-[#087A5B] to-[#0D9488] text-white shadow-xs">
          <Bot className="size-4" aria-hidden="true" />
        </div>
      )}
      <div
        className={`max-w-3xl rounded-2xl px-4 py-3 text-sm shadow-xs ${
          isUser
            ? 'bg-gradient-to-br from-[#087A5B] to-[#0B8068] text-white'
            : 'border border-[#D8E6DF] bg-[#F5FAF7]/90 text-[#172923]'
        }`}
      >
        {isStreamingEmpty ? (
          <div className="flex items-center gap-2 py-0.5 text-xs font-medium text-[#64756D]">
            <Loader2 className="size-3.5 animate-spin text-[#087A5B]" aria-hidden="true" />
            <span>Thinking…</span>
            <span className="inline-flex gap-1" aria-hidden="true">
              <span className="size-1.5 rounded-full bg-[#087A5B]/60 animate-bounce" />
              <span className="size-1.5 rounded-full bg-[#087A5B]/60 animate-bounce [animation-delay:120ms]" />
              <span className="size-1.5 rounded-full bg-[#087A5B]/60 animate-bounce [animation-delay:240ms]" />
            </span>
          </div>
        ) : (
          <MarkdownMessage content={message.content} isUser={isUser} />
        )}

        {!isUser && !message.isStreaming && (
          <>
            {(message.answer_status === 'llm_unavailable_fallback' ||
              message.insufficient_evidence) && (
              <div className="mt-2 rounded-lg border border-amber-200 bg-amber-50 px-2.5 py-1.5 text-[11px] text-amber-900">
                {message.answer_status === 'llm_unavailable_fallback'
                  ? 'Fallback summary: AI model unavailable; grounded on workspace records.'
                  : 'Limited evidence: verified local or regulatory data was not found for every part of this answer.'}
              </div>
            )}
            <CollapsibleCitations citations={message.citations} />
            {message.suggested_actions?.length > 0 && (
              <div className="mt-2.5 flex flex-wrap gap-2 border-t border-slate-200/80 pt-2">
                {message.suggested_actions.map((act, idx) =>
                  act.target_route ? (
                    <Link
                      key={`${act.action_type}-${idx}`}
                      to={act.target_route}
                      title={act.details || act.label}
                      className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1 text-xs font-medium ${
                        act.requires_confirmation
                          ? 'border-amber-300 bg-amber-50 text-amber-900 hover:bg-amber-100'
                          : 'border-[#B7DFCE] bg-white text-[#064B3C] hover:bg-[#E8F5EF]'
                      }`}
                    >
                      <Sparkles className="size-3" aria-hidden="true" />
                      <span>{act.label}</span>
                      {act.requires_confirmation && (
                        <span className="text-[10px] text-amber-700">(Confirm)</span>
                      )}
                    </Link>
                  ) : null,
                )}
              </div>
            )}
          </>
        )}

        {!message.isStreaming && message.created_at && (
          <div
            className={`mt-1.5 text-[10px] ${isUser ? 'text-emerald-100' : 'text-[#64756D]'}`}
          >
            {formatTimestamp(message.created_at)}
          </div>
        )}
      </div>
      {isUser && (
        <div className="flex size-8 shrink-0 items-center justify-center rounded-full bg-slate-200 text-slate-700">
          <User className="size-4" aria-hidden="true" />
        </div>
      )}
    </div>
  )
}

export function CopilotPage() {
  const [searchParams] = useSearchParams()
  const initialProductId = searchParams.get('productId') || ''
  const initialJobId = searchParams.get('jobId') || ''

  const { products, jobs, addToast } = useWorkspace()

  const [selectedProductId, setSelectedProductId] = useState(
    initialProductId || products[0]?.id || '',
  )
  const [selectedJobId, setSelectedJobId] = useState(initialJobId || jobs[0]?.job_id || '')
  const [targetLocation, setTargetLocation] = useState('')

  const [conversations, setConversations] = useState([])
  const [activeConversationId, setActiveConversationId] = useState('')
  const [messages, setMessages] = useState([])
  const [loadingList, setLoadingList] = useState(false)
  const [loadingThread, setLoadingThread] = useState(false)
  const [sending, setSending] = useState(false)
  const [error, setError] = useState(null)

  const [draft, setDraft] = useState('')
  const [failedSubmission, setFailedSubmission] = useState(null)
  const [mobileHistoryOpen, setMobileHistoryOpen] = useState(false)
  const messagesEndRef = useRef(null)
  const abortControllerRef = useRef(null)

  const filteredJobs = useMemo(() => {
    if (!selectedProductId) return jobs
    return jobs.filter((j) => !j.product_id || j.product_id === selectedProductId)
  }, [jobs, selectedProductId])

  const loadConversations = useCallback(async (prodId, jobId) => {
    setLoadingList(true)
    try {
      const params = {}
      if (prodId) params.product_id = prodId
      if (jobId) params.job_id = jobId
      const data = await listCopilotConversations(params)
      setConversations(data?.conversations || [])
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setLoadingList(false)
    }
  }, [])

  const openConversation = useCallback(async (conversationId) => {
    if (!conversationId) return
    setActiveConversationId(conversationId)
    setMobileHistoryOpen(false)
    setLoadingThread(true)
    setError(null)
    try {
      const detail = await getCopilotConversation(conversationId)
      setMessages(detail?.messages || [])
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setLoadingThread(false)
    }
  }, [])

  useEffect(() => {
    let cancelled = false
    async function init() {
      const params = {}
      if (selectedProductId) params.product_id = selectedProductId
      if (selectedJobId) params.job_id = selectedJobId
      try {
        const data = await listCopilotConversations(params)
        if (!cancelled) {
          setConversations(data?.conversations || [])
        }
      } catch (err) {
        if (!cancelled) setError(extractErrorMessage(err))
      }
    }
    init()
    return () => {
      cancelled = true
    }
  }, [selectedProductId, selectedJobId])

  useEffect(() => {
    if (messagesEndRef.current && typeof messagesEndRef.current.scrollIntoView === 'function') {
      messagesEndRef.current.scrollIntoView({ behavior: 'smooth' })
    }
  }, [messages])

  const handleStopGenerating = () => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort()
      abortControllerRef.current = null
    }
    setSending(false)
    setMessages((prev) =>
      prev
        .map((m) =>
          m.isStreaming
            ? {
                ...m,
                isStreaming: false,
                content: m.content || '_Generation stopped._',
              }
            : m,
        ),
    )
  }

  const handleNewConversation = async () => {
    setError(null)
    try {
      const hasProductOrJob = Boolean(selectedProductId || selectedJobId)
      const conv = await createCopilotConversation({
        product_id: selectedProductId || null,
        job_id: selectedJobId || null,
        active_screen: 'copilot',
        target_location: targetLocation.trim() || null,
        allow_general: !hasProductOrJob,
      })
      setConversations((prev) => [conv, ...prev])
      setActiveConversationId(conv.id)
      setMessages([])
      setMobileHistoryOpen(false)
    } catch (err) {
      setError(extractErrorMessage(err))
    }
  }

  const handleArchiveConversation = async (convId) => {
    try {
      await updateCopilotConversation(convId, { is_archived: true })
      setConversations((prev) => prev.filter((c) => c.id !== convId))
      if (activeConversationId === convId) {
        setActiveConversationId('')
        setMessages([])
      }
      addToast('Conversation archived.', 'info')
    } catch (err) {
      setError(extractErrorMessage(err))
    }
  }

  const handleDeleteConversation = async (convId) => {
    try {
      await deleteCopilotConversation(convId)
      setConversations((prev) => prev.filter((c) => c.id !== convId))
      if (activeConversationId === convId) {
        setActiveConversationId('')
        setMessages([])
      }
      addToast('Conversation deleted.', 'info')
    } catch (err) {
      setError(extractErrorMessage(err))
    }
  }

  const submitMessage = async (textToSend, retryRequestId = null) => {
    const trimmed = textToSend.trim()
    if (!trimmed || sending) return
    if (trimmed.length > MAX_MESSAGE_CHARS) {
      setError(`Message cannot exceed ${MAX_MESSAGE_CHARS} characters.`)
      return
    }

    setSending(true)
    setError(null)
    const requestId = retryRequestId || buildRequestId()

    const tempUserId = `temp-user-${requestId}`
    const tempAssistantId = `temp-asst-${requestId}`

    const optimisticUser = {
      id: tempUserId,
      role: 'USER',
      content: trimmed,
      created_at: new Date().toISOString(),
    }
    const optimisticAssistant = {
      id: tempAssistantId,
      role: 'ASSISTANT',
      content: '',
      isStreaming: true,
    }

    setMessages((prev) => [...prev, optimisticUser, optimisticAssistant])
    if (!retryRequestId) {
      setDraft('')
    }

    const controller = new AbortController()
    abortControllerRef.current = controller

    try {
      let convId = activeConversationId
      if (!convId) {
        const hasProductOrJob = Boolean(selectedProductId || selectedJobId)
        const created = await createCopilotConversation({
          product_id: selectedProductId || null,
          job_id: selectedJobId || null,
          active_screen: 'copilot',
          target_location: targetLocation.trim() || null,
          allow_general: !hasProductOrJob,
        })
        convId = created.id
        setActiveConversationId(convId)
        setConversations((prev) => [created, ...prev])
      }

      const turnPayload = {
        content: trimmed,
        client_request_id: requestId,
        active_screen: 'copilot',
        target_location: targetLocation.trim() || null,
      }

      let finishedTurn = null
      let bufferedDelta = ''
      let rafId = null

      const flushDeltaBuffer = () => {
        rafId = null
        if (!bufferedDelta) return
        const chunk = bufferedDelta
        bufferedDelta = ''
        setMessages((prev) =>
          prev.map((m) =>
            m.id === tempAssistantId ? { ...m, content: `${m.content}${chunk}` } : m,
          ),
        )
      }

      let streamEventError = null
      try {
        await streamCopilotMessage(convId, turnPayload, {
          signal: controller.signal,
          onStart: () => {},
          onDelta: (ev) => {
            if (!ev?.text) return
            bufferedDelta += ev.text
            if (rafId === null) {
              if (typeof requestAnimationFrame === 'function') {
                rafId = requestAnimationFrame(flushDeltaBuffer)
              } else {
                flushDeltaBuffer()
              }
            }
          },
          onDone: (turn) => {
            if (rafId !== null && typeof cancelAnimationFrame === 'function') {
              cancelAnimationFrame(rafId)
            }
            flushDeltaBuffer()
            finishedTurn = turn
          },
          onError: (ev) => {
            streamEventError = new Error(ev?.detail || ev?.message || 'Copilot stream interrupted.')
          },
        })
        if (streamEventError) {
          throw streamEventError
        }
      } catch (streamErr) {
        if (rafId !== null && typeof cancelAnimationFrame === 'function') {
          cancelAnimationFrame(rafId)
        }
        const hadDelta = Boolean(bufferedDelta)
        bufferedDelta = ''
        if (streamErr?.name === 'AbortError' || controller.signal.aborted) {
          return
        }
        const st = streamErr?.status
        const isProxyOrRouteFallback =
          streamErr?.code === 'STREAM_NOT_FOUND' ||
          st === 405 ||
          st === 502 ||
          st === 504
        // Fallback seamlessly to synchronous endpoint if streaming route/proxy is unavailable before tokens start
        if (isProxyOrRouteFallback && !hadDelta && !streamEventError) {
          finishedTurn = await sendCopilotMessage(convId, turnPayload)
        } else {
          throw streamErr
        }
      }

      if (finishedTurn?.user_message && finishedTurn?.assistant_message) {
        setMessages((prev) => {
          const withoutTemps = prev.filter(
            (m) => m.id !== tempUserId && m.id !== tempAssistantId,
          )
          return [...withoutTemps, finishedTurn.user_message, finishedTurn.assistant_message]
        })
      } else {
        setMessages((prev) =>
          prev.map((m) => (m.id === tempAssistantId ? { ...m, isStreaming: false } : m)),
        )
      }

      setFailedSubmission(null)
      await loadConversations(selectedProductId, selectedJobId)
    } catch (err) {
      if (err?.name === 'AbortError' || controller.signal.aborted) {
        return
      }
      setMessages((prev) =>
        prev.filter((m) => m.id !== tempUserId && m.id !== tempAssistantId),
      )
      const msg = extractErrorMessage(err)
      setError(msg)
      setFailedSubmission({ content: trimmed, clientRequestId: requestId })
    } finally {
      if (abortControllerRef.current === controller) {
        abortControllerRef.current = null
      }
      setSending(false)
    }
  }

  const handleFormSubmit = (e) => {
    e.preventDefault()
    submitMessage(draft)
  }

  const handleComposerKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      if (!sending && draft.trim()) {
        submitMessage(draft)
      }
    }
  }

  const hasContext = Boolean(selectedProductId || selectedJobId)

  const sidebarContent = (
    <div className="flex h-full flex-col">
      <div className="flex items-center justify-between border-b border-slate-200 px-3 py-3">
        <span className="text-xs font-semibold uppercase tracking-wide text-slate-600">
          Conversations
        </span>
        <button
          type="button"
          onClick={handleNewConversation}
          className="inline-flex items-center gap-1 rounded-md bg-[#087A5B] px-2.5 py-1 text-xs font-medium text-white hover:bg-[#06634A]"
        >
          <MessageSquarePlus className="size-3.5" aria-hidden="true" />
          <span>New</span>
        </button>
      </div>

      <div className="flex-1 space-y-1 overflow-y-auto p-2">
        {loadingList ? (
          <div className="p-3 text-xs text-slate-500">Loading conversations…</div>
        ) : conversations.length === 0 ? (
          <div className="p-3 text-xs text-slate-500">
            No conversations yet. Start chatting right away!
          </div>
        ) : (
          conversations.map((conv) => {
            const isActive = conv.id === activeConversationId
            return (
              <div
                key={conv.id}
                className={`group flex items-center justify-between rounded-lg px-2.5 py-2 text-xs transition-colors ${
                  isActive
                    ? 'bg-[#E8F5EF] text-[#064B3C] ring-1 ring-[#B7DFCE]'
                    : 'text-[#172923] hover:bg-[#F5FAF7]'
                }`}
              >
                <button
                  type="button"
                  onClick={() => openConversation(conv.id)}
                  className="min-w-0 flex-1 text-left"
                >
                  <div className="truncate font-medium">{conv.title}</div>
                  <div className="text-[10px] text-slate-400">
                    {conv.message_count ?? 0} messages
                  </div>
                </button>
                <div className="ml-1 flex items-center gap-1">
                  <button
                    type="button"
                    onClick={() => handleArchiveConversation(conv.id)}
                    aria-label={`Archive ${conv.title}`}
                    title="Archive conversation"
                    className="rounded p-1 text-slate-400 hover:bg-white hover:text-slate-700"
                  >
                    <Archive className="size-3.5" />
                  </button>
                  <button
                    type="button"
                    onClick={() => handleDeleteConversation(conv.id)}
                    aria-label={`Delete ${conv.title}`}
                    title="Delete conversation"
                    className="rounded p-1 text-slate-400 hover:bg-white hover:text-rose-600"
                  >
                    <Trash2 className="size-3.5" />
                  </button>
                </div>
              </div>
            )
          })
        )}
      </div>
    </div>
  )

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold tracking-tight text-[#07372F]">
            Prodapt AI Copilot
          </h2>
          <p className="text-sm text-[#64756D]">
            Ask questions about regional market entry, compare states, plan pricing, or explore your product analysis.
          </p>
        </div>

        <button
          type="button"
          onClick={() => setMobileHistoryOpen(true)}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 lg:hidden"
        >
          <History className="size-4" aria-hidden="true" />
          <span>History ({conversations.length})</span>
        </button>
      </div>

      {/* Context Selector Bar */}
      <Card hud>
        <div className="grid gap-3 sm:grid-cols-3">
          <div>
            <label
              htmlFor="copilot-product-select"
              className="block text-xs font-medium text-slate-700"
            >
              Product Context (Optional)
            </label>
            <select
              id="copilot-product-select"
              value={selectedProductId}
              onChange={(e) => {
                setSelectedProductId(e.target.value)
                setActiveConversationId('')
                setMessages([])
              }}
              className="mt-1 w-full rounded-lg border border-[#cadbd2] bg-white px-3 py-2 text-sm text-[#172923] focus:border-[#087A5B] focus:outline-none focus:ring-2 focus:ring-[#087A5B]/20"
            >
              <option value="">General Chat (No product selected)</option>
              {products.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} ({p.product_type})
                </option>
              ))}
            </select>
          </div>

          <div>
            <label
              htmlFor="copilot-job-select"
              className="block text-xs font-medium text-[#172923]"
            >
              Analysis Run Context (Optional)
            </label>
            <select
              id="copilot-job-select"
              value={selectedJobId}
              onChange={(e) => {
                setSelectedJobId(e.target.value)
                setActiveConversationId('')
                setMessages([])
              }}
              className="mt-1 w-full rounded-lg border border-[#cadbd2] bg-white px-3 py-2 text-sm text-[#172923] focus:border-[#087A5B] focus:outline-none focus:ring-2 focus:ring-[#087A5B]/20"
            >
              <option value="">All / Product-level only</option>
              {filteredJobs.map((j) => {
                const label = formatAnalysisRunName(j, products)
                const sub = formatRunSubtitle(j)
                return (
                  <option key={j.job_id} value={j.job_id}>
                    {sub ? `${label} · ${sub}` : label}
                  </option>
                )
              })}
            </select>
          </div>

          <div>
            <label
              htmlFor="copilot-location-input"
              className="block text-xs font-medium text-slate-700"
            >
              Target State / Market Focus
            </label>
            <input
              id="copilot-location-input"
              type="text"
              list="copilot-state-suggestions"
              value={targetLocation}
              onChange={(e) => setTargetLocation(e.target.value)}
              placeholder="e.g. Maharashtra, Karnataka, Kerala"
              className="mt-1 w-full rounded-lg border border-[#cadbd2] bg-white px-3 py-2 text-sm text-[#172923] focus:border-[#087A5B] focus:outline-none focus:ring-2 focus:ring-[#087A5B]/20"
            />
            <datalist id="copilot-state-suggestions">
              {EXPANDED_INDIAN_STATES.map((st) => (
                <option key={st} value={st} />
              ))}
            </datalist>
          </div>
        </div>
      </Card>

      {error && (
        <div className="space-y-2">
          <ErrorBanner message={error} onDismiss={() => setError(null)} />
          {failedSubmission && (
            <button
              type="button"
              onClick={() =>
                submitMessage(failedSubmission.content, failedSubmission.clientRequestId)
              }
              className="inline-flex items-center gap-1.5 rounded-lg border border-rose-300 bg-white px-3 py-1.5 text-xs font-medium text-rose-700 hover:bg-rose-50"
            >
              <RefreshCw className="size-3.5" aria-hidden="true" />
              <span>Retry failed message</span>
            </button>
          )}
        </div>
      )}

      {/* Mobile History Drawer */}
      {mobileHistoryOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-[#07372F]/35 backdrop-blur-[1px]"
            onClick={() => setMobileHistoryOpen(false)}
            aria-hidden="true"
          />
          <div className="relative z-10 flex w-72 flex-col bg-white shadow-xl">
            <div className="flex items-center justify-between border-b border-slate-200 px-3 py-2.5">
              <span className="text-sm font-semibold text-slate-900">Conversation History</span>
              <button
                type="button"
                onClick={() => setMobileHistoryOpen(false)}
                aria-label="Close conversation history"
                className="rounded p-1 text-slate-500 hover:bg-slate-100"
              >
                <X className="size-4" />
              </button>
            </div>
            {sidebarContent}
          </div>
        </div>
      )}

      {/* Main Split Workspace */}
      <div className="grid gap-4 lg:grid-cols-12">
        <aside className="hidden lg:col-span-3 lg:block">
          <div className="hud-panel hud-corners h-[580px] overflow-hidden rounded-xl shadow-xs">
            {sidebarContent}
          </div>
        </aside>

        <section className="lg:col-span-9">
          <div className="hud-panel hud-corners flex h-[580px] flex-col overflow-hidden rounded-xl shadow-xs">
            {/* Chat Header */}
            <div className="flex items-center justify-between border-b border-slate-200 bg-slate-50/70 px-4 py-2.5">
              <div className="flex items-center gap-2 text-xs text-[#64756D]">
                <MessageSquareText className="size-4 text-[#087A5B]" aria-hidden="true" />
                <span className="font-medium text-[#07372F]">
                  {activeConversationId
                    ? 'Active Conversation'
                    : hasContext
                      ? 'Product & Market Strategy Session'
                      : 'General Market Advisor'}
                </span>
                {selectedJobId && <StatusBadge value="ACTIVE" />}
              </div>
              {targetLocation && (
                <span className="rounded-full bg-[#E8F5EF] px-2.5 py-0.5 text-[11px] font-medium text-[#064B3C]">
                  Focus: {targetLocation}
                </span>
              )}
            </div>

            {/* Messages Area */}
            <div className="flex-1 space-y-4 overflow-y-auto p-4">
              {loadingThread ? (
                <div className="flex items-center justify-center py-12 text-sm text-[#64756D]">
                  <Loader2 className="mr-2 size-4 animate-spin text-[#087A5B]" />
                  Loading conversation history…
                </div>
              ) : messages.length === 0 ? (
                <div className="mx-auto max-w-xl py-8 text-center animate-fade-up">
                  <div className="mx-auto flex size-14 items-center justify-center rounded-2xl bg-gradient-to-br from-[#E8F5EF] to-[#c9eadc] text-[#087A5B] shadow-xs">
                    <Sparkles className="size-6" aria-hidden="true" />
                  </div>
                  <h3 className="mt-3 text-base font-bold text-[#07372F]">
                    Ask Prodapt AI Copilot
                  </h3>
                  <p className="mt-1 text-sm text-[#64756D]">
                    Discuss any product idea, compare target countries or regions, refine packaging or pricing, or explore your analysis results.
                  </p>
                  <div className="mt-5 grid gap-2.5 text-left sm:grid-cols-2">
                    {EXAMPLE_QUESTIONS.map((q) => (
                      <button
                        key={q}
                        type="button"
                        onClick={() => submitMessage(q)}
                        disabled={sending}
                        className="rounded-xl border border-[#D8E6DF] bg-[#F5FAF7] px-3.5 py-2.5 text-xs font-medium text-[#172923] transition-all hover:-translate-y-0.5 hover:border-[#087A5B] hover:bg-[#E8F5EF] hover:text-[#07372F] hover:shadow-2xs"
                      >
                        {q}
                      </button>
                    ))}
                  </div>
                </div>
              ) : (
                messages.map((msg) => <MessageBubble key={msg.id} message={msg} />)
              )}

              <div ref={messagesEndRef} />
            </div>

            {/* Composer */}
            <form
              onSubmit={handleFormSubmit}
              className="border-t border-[#D8E6DF] bg-slate-50/75 p-3 sm:p-4"
            >
              <div className="flex items-end gap-2">
                <div className="flex-1">
                  <label htmlFor="copilot-message-input" className="sr-only">
                    Ask a question
                  </label>
                  <textarea
                    id="copilot-message-input"
                    rows={2}
                    value={draft}
                    onChange={(e) => setDraft(e.target.value)}
                    onKeyDown={handleComposerKeyDown}
                    disabled={sending}
                    placeholder={
                      hasContext
                        ? 'Ask about target markets, pricing, packaging, competitors, or your analysis…'
                        : 'Ask anything about launching or adapting a product in international or regional markets…'
                    }
                    className="input-control w-full resize-none px-3.5 py-2 text-sm disabled:bg-slate-100"
                  />
                  <div className="mt-1 flex justify-between text-[11px] text-slate-400">
                    <span>Press Enter to send · Shift+Enter for new line</span>
                    <span>
                      {draft.length}/{MAX_MESSAGE_CHARS}
                    </span>
                  </div>
                </div>
                {sending ? (
                  <button
                    type="button"
                    onClick={handleStopGenerating}
                    className="inline-flex h-10 items-center gap-1.5 rounded-lg border border-rose-300 bg-rose-50 px-4 text-sm font-medium text-rose-700 hover:bg-rose-100"
                  >
                    <Square className="size-3.5 fill-current" aria-hidden="true" />
                    <span>Stop</span>
                  </button>
                ) : (
                  <button
                    type="submit"
                    disabled={!draft.trim()}
                    className="inline-flex h-10 items-center gap-1.5 rounded-lg bg-[#087A5B] px-4 text-sm font-medium text-white hover:bg-[#06634A] disabled:cursor-not-allowed disabled:opacity-50"
                  >
                    <Send className="size-4" aria-hidden="true" />
                    <span>Send</span>
                  </button>
                )}
              </div>
            </form>
          </div>
        </section>
      </div>
    </div>
  )
}

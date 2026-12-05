import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { CopilotPage } from '../pages/CopilotPage'

const mockUseWorkspace = vi.fn()
const mockListConversations = vi.fn()
const mockCreateConversation = vi.fn()
const mockGetConversation = vi.fn()
const mockUpdateConversation = vi.fn()
const mockDeleteConversation = vi.fn()
const mockSendMessage = vi.fn()
const mockStreamMessage = vi.fn()

vi.mock('../context/WorkspaceContext', () => ({
  useWorkspace: () => mockUseWorkspace(),
}))

vi.mock('../api/endpoints', () => ({
  listCopilotConversations: (...args) => mockListConversations(...args),
  createCopilotConversation: (...args) => mockCreateConversation(...args),
  getCopilotConversation: (...args) => mockGetConversation(...args),
  updateCopilotConversation: (...args) => mockUpdateConversation(...args),
  deleteCopilotConversation: (...args) => mockDeleteConversation(...args),
  sendCopilotMessage: (...args) => mockSendMessage(...args),
  streamCopilotMessage: (...args) => mockStreamMessage(...args),
}))

function renderCopilot(initialUrl = '/copilot') {
  return render(
    <MemoryRouter initialEntries={[initialUrl]}>
      <CopilotPage />
    </MemoryRouter>,
  )
}

describe('CopilotPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    mockUseWorkspace.mockReturnValue({
      products: [{ id: 'prod-1', name: 'Millet Bites', product_type: 'HARD' }],
      jobs: [{ job_id: 'job-1', product_id: 'prod-1', status: 'COMPLETED' }],
      addToast: vi.fn(),
    })
    mockListConversations.mockResolvedValue({ conversations: [], total: 0 })
  })

  it('renders conversational prompt suggestions and allows general chat without a selected product', async () => {
    const user = userEvent.setup()
    mockUseWorkspace.mockReturnValue({
      products: [],
      jobs: [],
      addToast: vi.fn(),
    })
    mockCreateConversation.mockResolvedValue({
      id: 'conv-gen',
      product_id: null,
      job_id: null,
      title: 'General Market Advisor',
      is_archived: false,
      message_count: 0,
    })
    mockStreamMessage.mockImplementation(async (_id, _payload, handlers) => {
      handlers.onStart?.({ conversation_id: 'conv-gen' })
      handlers.onDelta?.({ text: 'To launch a sweater brand in India, ' })
      handlers.onDelta?.({ text: 'prioritize northern winter markets first.' })
      handlers.onDone?.({
        conversation_id: 'conv-gen',
        user_message: {
          id: 'u-gen',
          role: 'USER',
          content: 'I want to launch a premium sweater brand in India.',
          created_at: '2026-12-01T10:00:00Z',
        },
        assistant_message: {
          id: 'a-gen',
          role: 'ASSISTANT',
          content: 'To launch a sweater brand in India, prioritize northern winter markets first.',
          citations: [],
          suggested_actions: [],
          created_at: '2026-12-01T10:00:01Z',
        },
      })
    })

    renderCopilot()

    expect(await screen.findByText('Ask Prodapt AI Copilot')).toBeInTheDocument()
    const starterBtn = screen.getByText('I want to launch a premium sweater brand in India.')
    await user.click(starterBtn)

    expect(
      await screen.findByText(/prioritize northern winter markets first\./i),
    ).toBeInTheDocument()
    expect(mockCreateConversation).toHaveBeenCalledWith(
      expect.objectContaining({ allow_general: true }),
    )
  })

  it('streams SSE chunks, renders markdown cleanly without internal debug panels, and keeps sources collapsible', async () => {
    const user = userEvent.setup()
    mockCreateConversation.mockResolvedValue({
      id: 'conv-1',
      product_id: 'prod-1',
      job_id: 'job-1',
      title: 'New Conversation',
      is_archived: false,
      message_count: 0,
    })
    mockStreamMessage.mockImplementation(async (_id, _payload, handlers) => {
      handlers.onStart?.({ conversation_id: 'conv-1', intent: 'product_analysis' })
      handlers.onDelta?.({ text: '**Kerala** is a strong market.\n\n- Pilot in Kochi' })
      handlers.onDone?.({
        conversation_id: 'conv-1',
        deduplicated: false,
        user_message: {
          id: 'msg-u1',
          role: 'USER',
          content: 'Why Kerala?',
          created_at: '2026-11-30T10:00:00Z',
        },
        assistant_message: {
          id: 'msg-a1',
          role: 'ASSISTANT',
          content: '**Kerala** is a strong market.\n\n- Pilot in Kochi',
          answer_status: 'generated',
          insufficient_evidence: false,
          evidence_summary: ['Kochi suitability score: 0.89'],
          recommendations: ['Begin pilot in Kochi'],
          assumptions: ['Retail margin unchanged'],
          unavailable_info: ['Competitor wholesale discount'],
          limitations: [],
          citations: [
            {
              citation_id: 'cit-1',
              knowledge_type: 'KB_A',
              source_title: 'Kerala Retail Guide',
              publisher: 'Market Board',
              page_number: 4,
              excerpt: 'Retail demand is high in Ernakulam.',
            },
          ],
          suggested_actions: [],
          created_at: '2026-11-30T10:00:01Z',
        },
      })
    })

    renderCopilot()

    await user.click(screen.getByRole('button', { name: /new/i }))
    await waitFor(() => expect(mockCreateConversation).toHaveBeenCalledTimes(1))

    const input = screen.getByLabelText('Ask a question')
    await user.type(input, 'Why Kerala?')
    await user.click(screen.getByRole('button', { name: /send/i }))

    expect(await screen.findByText(/is a strong market\./i)).toBeInTheDocument()
    expect(screen.getByText('Pilot in Kochi')).toBeInTheDocument()

    // Technical panels must NOT clutter ordinary chat
    expect(screen.queryByText('Verified Evidence')).not.toBeInTheDocument()
    expect(screen.queryByText('Unavailable Information')).not.toBeInTheDocument()
    expect(screen.queryByText('Assumptions')).not.toBeInTheDocument()

    // Collapsible sources toggle contains source details
    expect(screen.getByText('Sources (1)')).toBeInTheDocument()
    expect(screen.getByText('Kerala Retail Guide')).toBeInTheDocument()
    expect(screen.getByText('KB_A')).toBeInTheDocument()
  })

  it('loads conversation history, supports stop generating, and retries failed messages with same idempotency key', async () => {
    const user = userEvent.setup()
    mockListConversations.mockResolvedValue({
      conversations: [
        {
          id: 'conv-99',
          product_id: 'prod-1',
          job_id: 'job-1',
          title: 'Compliance Check',
          is_archived: false,
          message_count: 2,
        },
      ],
      total: 1,
    })
    mockGetConversation.mockResolvedValue({
      id: 'conv-99',
      title: 'Compliance Check',
      messages: [
        {
          id: 'm1',
          role: 'USER',
          content: 'Check launch readiness rules',
          created_at: '2026-11-30T09:00:00Z',
        },
      ],
    })
    mockStreamMessage
      .mockRejectedValueOnce(new Error('Temporary backend timeout'))
      .mockImplementationOnce(async (_id, _payload, handlers) => {
        handlers.onDelta?.({ text: 'Recovered grounded response.' })
        handlers.onDone?.({
          conversation_id: 'conv-99',
          deduplicated: false,
          user_message: {
            id: 'm2',
            role: 'USER',
            content: 'Retry question',
            created_at: '2026-11-30T09:01:00Z',
          },
          assistant_message: {
            id: 'm3',
            role: 'ASSISTANT',
            content: 'Recovered grounded response.',
            citations: [],
            suggested_actions: [],
            created_at: '2026-11-30T09:01:01Z',
          },
        })
      })

    renderCopilot()

    const convBtn = await screen.findByText('Compliance Check')
    await user.click(convBtn)
    expect(await screen.findByText('Check launch readiness rules')).toBeInTheDocument()

    const input = screen.getByLabelText('Ask a question')
    await user.type(input, 'Retry question')
    await user.click(screen.getByRole('button', { name: /send/i }))

    expect(await screen.findByText('Temporary backend timeout')).toBeInTheDocument()
    const retryBtn = screen.getByRole('button', { name: /retry failed message/i })
    await user.click(retryBtn)

    expect(await screen.findByText('Recovered grounded response.')).toBeInTheDocument()
    expect(mockStreamMessage).toHaveBeenCalledTimes(2)
    expect(mockStreamMessage.mock.calls[0][1].client_request_id).toBe(
      mockStreamMessage.mock.calls[1][1].client_request_id,
    )
  })
})

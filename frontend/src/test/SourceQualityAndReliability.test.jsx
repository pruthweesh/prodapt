import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import { AgentResultCard } from '../components/agents/AgentResultCard'
import { CopilotPage } from '../pages/CopilotPage'
import { PlaybookPage } from '../pages/PlaybookPage'

vi.mock('../context/WorkspaceContext', () => ({
  useWorkspace: () => ({
    products: [{ id: 'p1', name: 'AquaPure UV Filter' }],
    jobs: [{ job_id: 'j1', product_id: 'p1', status: 'COMPLETED' }],
    addToast: vi.fn(),
  }),
}))

vi.mock('../api/endpoints', () => ({
  getPipelineStatus: vi.fn().mockResolvedValue({ job_id: 'j1', status: 'COMPLETED' }),
  getPlaybookByJob: vi.fn().mockResolvedValue({
    playbook_id: 'pb1',
    job_id: 'j1',
    product_id: 'p1',
    product_name: 'AquaPure UV Filter',
    target_location: 'Kerala',
    title: 'AquaPure UV Filter — Expansion Playbook (Kerala)',
    completion_status: 'COMPLETE',
    version: 1,
    generated_at: '2026-12-04T12:00:00Z',
    has_pdf: false,
    pdf_filename: null,
    available_agents: ['compliance_validator'],
    missing_agents: [],
    missing_sections: [],
    human_review_required: true,
    human_review_reasons: ['Verify official BIS requirements.'],
    executive_metrics: {
      launch_readiness: 'CONDITIONAL_ON_COMPLIANCE',
      compliance_status: 'REQUIRES_HUMAN_REVIEW',
    },
    source_quality_summary: {
      total_citations: 1,
      high_quality: 0,
      medium_quality: 0,
      low_quality: 1,
      unverified: 0,
      fallback_agents: ['compliance_validator'],
    },
    sections: [
      {
        section_number: 1,
        section_key: 'executive_summary',
        title: 'Executive Summary',
        status: 'PARTIAL',
        summary: 'Summary.',
        source_agents: ['compliance_validator'],
        items: [],
        tables: [],
        warnings: [],
        missing_data_notes: [],
        human_review_required: false,
      },
    ],
    citations: [
      {
        citation_key: 'EXT-1',
        source_title: 'Commercial BIS Guide',
        source_url: 'https://indiafilings.com/bis',
        publisher: 'indiafilings.com',
        authority_category: 'COMMERCIAL_INFORMATION',
        quality_label: 'LOW',
        freshness_status: 'UNKNOWN_DATE',
        verification_state: 'SEARCH_RESULT_ONLY',
        limitations: ['Commercial/consultancy source; cannot independently establish legal compliance.'],
        agent_sources: ['compliance_validator'],
      },
    ],
    limitations: ['Deterministic fallback active on compliance_validator.'],
  }),
  listCopilotConversations: vi.fn().mockResolvedValue({
    conversations: [{ id: 'c1', title: 'Kerala Check', product_id: 'p1', job_id: 'j1' }],
  }),
  getCopilotConversation: vi.fn().mockResolvedValue({
    id: 'c1',
    title: 'Kerala Check',
    messages: [
      {
        id: 'm1',
        role: 'ASSISTANT',
        content: 'Here is a preliminary overview.',
        answer_status: 'llm_unavailable_fallback',
        insufficient_evidence: false,
        citations: [
          {
            citation_key: 'WEB-1',
            knowledge_type: 'WEB',
            source_title: 'LinkedIn Compliance Guide',
            source_url: 'https://linkedin.com/pulse/bis',
            publisher: 'linkedin.com',
            authority_category: 'SOCIAL_MEDIA',
            quality_label: 'UNVERIFIED',
            freshness_status: 'UNKNOWN_DATE',
            verification_state: 'SEARCH_RESULT_ONLY',
            limitations: ['Social media source; cannot independently establish factual or regulatory claims.'],
          },
        ],
        created_at: '2026-12-04T12:00:00Z',
      },
    ],
  }),
  createCopilotConversation: vi.fn(),
  sendCopilotMessage: vi.fn(),
  streamCopilotMessage: vi.fn(),
}))

describe('Source Quality & Execution Provenance UI', () => {
  it('renders execution mode badge, fallback warning, quality counts, clickable source links, missing date, and limitations on AgentResultCard', () => {
    const record = {
      agent_name: 'compliance_validator',
      status: 'COMPLETED',
      confidence: 'LOW',
      has_data: true,
      created_at: '2026-12-04T12:00:00Z',
      output_data: {
        overall_compliance_status: 'REQUIRES_HUMAN_REVIEW',
        requirements_evaluated: 1,
        human_review_items: [{ requirement_name: 'External Regulatory Reference', compliance_status: 'REQUIRES_HUMAN_REVIEW', severity: 'MEDIUM' }],
        corrective_actions: [],
        warnings: [],
        external_research_notes: {
          status: 'OK',
          retrieved_at: '2026-12-04T12:00:00Z',
          stale_source_count: 1,
          contradiction_detected: true,
          sources: [
            {
              title: 'Commercial BIS Consultant',
              url: 'https://www.indiafilings.com/bis-registration',
              publisher: 'indiafilings.com',
              authority_category: 'COMMERCIAL_INFORMATION',
              quality_label: 'LOW',
              freshness_status: 'UNKNOWN_DATE',
              published_date: null,
              retrieved_at: '2026-12-04T12:00:00Z',
              verification_state: 'SEARCH_RESULT_ONLY',
              limitations: ['Commercial/consultancy source; cannot independently establish legal compliance.'],
            },
          ],
        },
        execution_provenance: {
          execution_mode: 'DETERMINISTIC_FALLBACK',
          fallback_used: true,
          source_count: 1,
          high_quality_source_count: 0,
          medium_quality_source_count: 0,
          low_quality_source_count: 1,
          unverified_source_count: 0,
          source_quality: 'LOW',
          analysis_confidence: 'LOW',
          recommendation_reliability: 'LOW',
        },
      },
    }

    const { container } = render(<AgentResultCard record={record} />)
    expect(screen.getByText('DETERMINISTIC FALLBACK')).toBeInTheDocument()
    expect(screen.getByText(/Evidence & Reliability Notice/i)).toBeInTheDocument()
    expect(screen.getByText(/AI synthesis fell back to deterministic rules/i)).toBeInTheDocument()
    expect(screen.getByText(/Compliance requires human legal verification/i)).toBeInTheDocument()
    expect(screen.getByText(/Conflicting evidence detected/i)).toBeInTheDocument()
    expect(screen.getByText(/outdated/i)).toBeInTheDocument()
    expect(screen.getByText(/search-result snippets only/i)).toBeInTheDocument()
    expect(screen.getByText('Evidence Quality Summary')).toBeInTheDocument()
    expect(screen.getByText('High Quality')).toBeInTheDocument()
    expect(screen.getByText('Quality: LOW')).toBeInTheDocument()
    expect(screen.getByText(/Published: Date unknown/i)).toBeInTheDocument()

    const link = screen.getByRole('link', { name: /Commercial BIS Consultant/i })
    expect(link).toHaveAttribute('href', 'https://www.indiafilings.com/bis-registration')
    // Verify responsive grid classes on evidence counts bar
    expect(container.querySelector('.grid-cols-2')).toBeTruthy()
  })

  it('renders Playbook evidence quality summary and citation limitations', async () => {
    render(
      <MemoryRouter initialEntries={['/playbook?jobId=j1']}>
        <PlaybookPage />
      </MemoryRouter>,
    )
    expect(await screen.findByText(/Evidence Quality & Execution Provenance/i)).toBeInTheDocument()
    expect(screen.getByText(/\[EXT-1\] Commercial BIS Guide/i)).toBeInTheDocument()
    expect(screen.getByText('Quality: LOW')).toBeInTheDocument()
    expect(screen.getByText(/cannot independently establish legal compliance/i)).toBeInTheDocument()
    const sourceLink = screen.getByRole('link', { name: 'Source' })
    expect(sourceLink).toHaveAttribute('href', 'https://indiafilings.com/bis')
  })

  it('renders Copilot fallback banner and unverified web citation quality badges', async () => {
    const user = userEvent.setup()
    render(
      <MemoryRouter initialEntries={['/copilot']}>
        <CopilotPage />
      </MemoryRouter>,
    )
    const convBtn = await screen.findByText('Kerala Check')
    await user.click(convBtn)
    expect(await screen.findByText(/Fallback summary: AI model unavailable/i)).toBeInTheDocument()
    expect(screen.getByText('LinkedIn Compliance Guide')).toBeInTheDocument()
    expect(screen.getByText('Quality: UNVERIFIED')).toBeInTheDocument()
    expect(screen.getByText(/Social media source; cannot independently establish/i)).toBeInTheDocument()
  })
})

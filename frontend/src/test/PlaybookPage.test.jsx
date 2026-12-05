import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { PlaybookPage } from '../pages/PlaybookPage'

const mockUseWorkspace = vi.fn()
const mockGetPipelineStatus = vi.fn()
const mockGetPlaybookByJob = vi.fn()
const mockGeneratePlaybook = vi.fn()
const mockRegeneratePlaybook = vi.fn()
const mockExportPlaybookPdf = vi.fn()
const mockDownloadPlaybookPdf = vi.fn()

vi.mock('../context/WorkspaceContext', () => ({
  useWorkspace: () => mockUseWorkspace(),
}))

vi.mock('../api/endpoints', () => ({
  getPipelineStatus: (...args) => mockGetPipelineStatus(...args),
  getPlaybookByJob: (...args) => mockGetPlaybookByJob(...args),
  generatePlaybook: (...args) => mockGeneratePlaybook(...args),
  regeneratePlaybook: (...args) => mockRegeneratePlaybook(...args),
  exportPlaybookPdf: (...args) => mockExportPlaybookPdf(...args),
  downloadPlaybookPdf: (...args) => mockDownloadPlaybookPdf(...args),
}))

const SAMPLE_PLAYBOOK = {
  playbook_id: 'pb-1111',
  job_id: 'job-1111',
  product_id: 'prod-1111',
  product_name: 'Millet Bites',
  target_location: 'Bengaluru, Karnataka',
  title: 'Millet Bites — Expansion Playbook (Bengaluru, Karnataka)',
  completion_status: 'PARTIAL',
  version: 1,
  generated_at: '2026-11-30T10:00:00Z',
  has_pdf: false,
  pdf_filename: null,
  available_agents: ['product_profiler'],
  missing_agents: ['risk_simulator'],
  missing_sections: ['Risk Assessment and Mitigation'],
  human_review_required: true,
  human_review_reasons: ['Compliance Validator requires FSSAI label verification.'],
  executive_metrics: {
    target_location: 'Bengaluru, Karnataka',
    launch_readiness: 'CONDITIONAL_ON_COMPLIANCE',
    compliance_status: 'COMPLIANT_WITH_WARNINGS',
    overall_risk_level: 'MEDIUM',
    top_suitability_score: 0.84,
  },
  sections: [
    {
      section_number: 1,
      section_key: 'executive_summary',
      title: 'Executive Summary',
      status: 'PARTIAL',
      summary: 'Summary for Millet Bites.',
      source_agents: ['product_profiler'],
      items: [
        {
          label: 'Launch Readiness',
          value: 'CONDITIONAL_ON_COMPLIANCE',
          claim_type: 'RECOMMENDATION',
          confidence: 'MEDIUM',
          human_review_required: true,
        },
      ],
      tables: [],
      warnings: ['Partial evidence warning'],
      missing_data_notes: ['Risk Simulator output unavailable.'],
      human_review_required: true,
    },
  ],
  citations: [
    {
      citation_key: 'KB-A-001',
      source_title: 'FSSAI Labeling Guidelines',
      source_url: 'https://fssai.gov.in',
      publisher: 'FSSAI',
      agent_sources: ['compliance_validator'],
    },
  ],
  limitations: ['Partial pipeline data'],
}

function renderPage(initialUrl = '/playbook') {
  return render(
    <MemoryRouter initialEntries={[initialUrl]}>
      <PlaybookPage />
    </MemoryRouter>,
  )
}

describe('PlaybookPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    mockUseWorkspace.mockReturnValue({
      jobs: [{ job_id: 'job-1111', status: 'COMPLETED' }],
      addToast: vi.fn(),
    })
  })

  it('renders empty state when no pipeline job is available', () => {
    mockUseWorkspace.mockReturnValue({ jobs: [], addToast: vi.fn() })
    renderPage('/playbook')
    expect(screen.getByText('No pipeline job selected')).toBeInTheDocument()
  })

  it('explains why playbook cannot be generated for an in-progress pipeline', async () => {
    mockGetPipelineStatus.mockResolvedValue({ job_id: 'job-1111', status: 'RUNNING' })
    mockGetPlaybookByJob.mockRejectedValue({ status: 404 })

    renderPage('/playbook?jobId=job-1111')
    expect(await screen.findByText('Playbook cannot be generated yet')).toBeInTheDocument()
  })

  it('renders partial playbook, human review banner, citations, and exports PDF', async () => {
    const user = userEvent.setup()
    mockGetPipelineStatus.mockResolvedValue({ job_id: 'job-1111', status: 'COMPLETED' })
    mockGetPlaybookByJob.mockResolvedValue(SAMPLE_PLAYBOOK)
    mockExportPlaybookPdf.mockResolvedValue({
      filename: 'prodapt_playbook_pb-1111_v1.pdf',
      size_bytes: 4096,
    })
    mockDownloadPlaybookPdf.mockResolvedValue({ data: new Uint8Array([37, 80, 68, 70]) })
    window.URL.createObjectURL = vi.fn(() => 'blob:mock-url')
    window.URL.revokeObjectURL = vi.fn()

    renderPage('/playbook?jobId=job-1111')

    expect(await screen.findByText(SAMPLE_PLAYBOOK.title)).toBeInTheDocument()
    expect(screen.getByText(/Human Review Required Before Market Launch/i)).toBeInTheDocument()
    expect(screen.getByText(/\[KB-A-001\] FSSAI Labeling Guidelines/i)).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: /Export & Download PDF/i }))
    await waitFor(() => {
      expect(mockExportPlaybookPdf).toHaveBeenCalledWith('pb-1111')
      expect(mockDownloadPlaybookPdf).toHaveBeenCalledWith('pb-1111')
    })
  })

  it('displays error banner when API call fails', async () => {
    mockGetPipelineStatus.mockRejectedValue(new Error('Backend unreachable'))
    renderPage('/playbook?jobId=job-1111')
    expect(await screen.findByRole('alert')).toHaveTextContent('Backend unreachable')
  })
})

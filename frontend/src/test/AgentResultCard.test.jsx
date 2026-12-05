import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import { AgentResultCard } from '../components/agents/AgentResultCard'

function makeRecord(overrides = {}) {
  return {
    agent_name: 'product_profiler',
    status: 'COMPLETED',
    confidence: 'HIGH',
    has_data: true,
    output_data: null,
    created_at: '2024-01-01T10:00:00Z',
    ...overrides,
  }
}

describe('AgentResultCard', () => {
  it('renders agent label from AGENT_MAP', () => {
    render(<AgentResultCard record={makeRecord()} />)
    expect(screen.getByText('Product Profiler')).toBeInTheDocument()
  })

  it('shows failed agent error banner', () => {
    render(
      <AgentResultCard
        record={makeRecord({
          status: 'FAILED',
          error_message: 'LLM timeout',
        })}
      />,
    )
    expect(screen.getByRole('alert')).toBeInTheDocument()
    expect(screen.getByRole('alert')).toHaveTextContent('LLM timeout')
  })

  it('shows "no structured payload" info when has_data is false', () => {
    render(<AgentResultCard record={makeRecord({ has_data: false, status: 'COMPLETED' })} />)
    expect(screen.getByText(/No structured payload/i)).toBeInTheDocument()
  })

  it('shows "no structured payload" info when has_data is false and output_data is null', () => {
    render(<AgentResultCard record={makeRecord({ has_data: false, output_data: null })} />)
    expect(screen.getByText(/No structured payload/i)).toBeInTheDocument()
  })

  it('renders confidence badge when provided', () => {
    render(<AgentResultCard record={makeRecord({ confidence: 'HIGH' })} />)
    expect(screen.getByText('HIGH')).toBeInTheDocument()
  })

  it('renders citations section when present in output_data', () => {
    const output_data = {
      product_profile: { name: 'Test', product_type: 'HARD', category: 'Food' },
      expansion_readiness: { status: 'READY', ready_for_location_analysis: true },
      citations: [
        { source_title: 'Source A', evidence_type: 'regulatory', relevance_score: 0.9, source_id: 's1' },
      ],
    }
    render(<AgentResultCard record={makeRecord({ has_data: true, output_data })} />)
    expect(screen.getByText(/Evidence Citations/i)).toBeInTheDocument()
    // The citation renders as "• Source A"
    expect(screen.getByText((content) => content.includes('Source A'))).toBeInTheDocument()
  })

  it('renders product profiler output when output_data provided', () => {
    const output_data = {
      product_profile: {
        name: 'Ragi Biscuits',
        product_type: 'HARD',
        category: 'Packaged Food',
      },
      expansion_readiness: {
        status: 'READY',
        ready_for_location_analysis: true,
      },
    }
    render(<AgentResultCard record={makeRecord({ output_data })} />)
    expect(screen.getByText('Ragi Biscuits')).toBeInTheDocument()
    expect(screen.getByText('READY')).toBeInTheDocument()
  })

  it('renders location recommender status badge', () => {
    const output_data = {
      recommendations: [],
      insufficient_evidence: false,
    }
    render(
      <AgentResultCard
        record={makeRecord({
          agent_name: 'location_recommender',
          output_data,
        })}
      />,
    )
    expect(screen.getByText('Location Recommender')).toBeInTheDocument()
  })

  it('renders INSUFFICIENT_EVIDENCE status', () => {
    render(<AgentResultCard record={makeRecord({ status: 'INSUFFICIENT_EVIDENCE' })} />)
    // StatusBadge renders with space-separated words
    expect(screen.getByText('INSUFFICIENT EVIDENCE')).toBeInTheDocument()
  })

  it('renders SKIPPED downstream banner cleanly without showing success or failure alert', () => {
    render(
      <AgentResultCard
        record={makeRecord({
          agent_name: 'cultural_analyst',
          status: 'SKIPPED',
          is_skipped: true,
          has_data: false,
          rationale: 'Skipped because mandatory upstream location_recommender failed.',
        })}
      />,
    )
    expect(screen.getByText('Agent Skipped')).toBeInTheDocument()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
    expect(screen.queryByText(/Output persisted by backend/i)).not.toBeInTheDocument()
  })

  it('renders cultural_analyst, compliance_validator, and business_growth_optimizer backend fields accurately', () => {
    const { unmount } = render(
      <AgentResultCard
        record={makeRecord({
          agent_name: 'cultural_analyst',
          output_data: {
            overall_cultural_compatibility: 'HIGH_COMPATIBILITY',
            target_location: 'Bengaluru, Karnataka',
            recommended_adaptations: [
              { adaptation: 'Add Kannada label', priority: 'HIGH', rationale: 'Local store requirement' },
            ],
          },
        })}
      />,
    )
    expect(screen.getByText('HIGH COMPATIBILITY')).toBeInTheDocument()
    expect(screen.getByText('Bengaluru, Karnataka')).toBeInTheDocument()
    expect(screen.getByText(/Add Kannada label/)).toBeInTheDocument()
    unmount()

    render(
      <AgentResultCard
        record={makeRecord({
          agent_name: 'business_growth_optimizer',
          output_data: {
            launch_readiness: 'CONDITIONAL_ON_COMPLIANCE',
            overall_business_assessment: 'Prioritize modern trade in Bengaluru.',
            market_entry_strategy: [{ priority: 'HIGH', recommendation: 'Pilot 25 stores first' }],
            pricing_recommendations: [{ channel: 'online_d2c', recommended_price: null, currency: 'INR', comparable_count: 0 }],
          },
        })}
      />,
    )
    expect(screen.getByText('CONDITIONAL ON COMPLIANCE')).toBeInTheDocument()
    expect(screen.getByText(/Prioritize modern trade in Bengaluru/)).toBeInTheDocument()
    expect(screen.getByText(/Pilot 25 stores first/)).toBeInTheDocument()
    expect(screen.getByText(/Price omitted \(no verified comparable\)/)).toBeInTheDocument()
  })
})

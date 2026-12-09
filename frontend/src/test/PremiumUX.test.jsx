import { fireEvent, render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { AgentWorkflowVisualizer } from '../components/agents/AgentWorkflowVisualizer'
import {
  FinancialEconomicsChart,
  MarketComparisonBarChart,
  OpportunityPortfolioChart,
} from '../components/charts/MarketAnalyticsCharts'
import { GlobalMarketAtlas } from '../components/map/GlobalMarketAtlas'
import {
  CinematicReveal,
  HudStaggerGrid,
  HudStaggerItem,
  SpringInteractive,
} from '../components/motion/MotionPrimitives'
import { AmbientStage } from '../components/visuals/AmbientStage'

describe('Premium UI Components (Global Atlas, 10-Agent DAG, Market Charts)', () => {
  it('renders GlobalMarketAtlas in 2D fallback mode in headless environments with real non-India markers', () => {
    const onSelect = vi.fn()
    const onDetailed = vi.fn()
    render(
      <GlobalMarketAtlas
        markers={[
          { id: 'jp', title: 'Japan', city: 'Tokyo', latitude: 35.6762, longitude: 139.6503, overallScore: 0.84 },
          { id: 'br', title: 'Brazil', city: 'São Paulo', latitude: -23.5505, longitude: -46.6333, isMandatory: true },
        ]}
        onSelectMarker={onSelect}
        onOpenDetailedMap={onDetailed}
      />,
    )

    expect(screen.getByTestId('global-market-atlas')).toBeInTheDocument()
    expect(screen.getByRole('img', { name: /Global 2D market atlas map/i })).toBeInTheDocument()
    expect(screen.getByText(/2 pinned/i)).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: /Japan/i }))
    expect(onSelect).toHaveBeenCalledWith(expect.objectContaining({ id: 'jp', title: 'Japan' }))

    fireEvent.click(screen.getByRole('button', { name: /Detailed Map/i }))
    expect(onDetailed).toHaveBeenCalledOnce()
  })

  it('renders empty state gracefully without fabricating market pins when markers list is empty', () => {
    render(<GlobalMarketAtlas markers={[]} />)
    expect(screen.getByText(/0 pinned/i)).toBeInTheDocument()
    expect(screen.getByText(/No geocoded market coordinates loaded yet/i)).toBeInTheDocument()
  })

  it('renders AgentWorkflowVisualizer strictly for all 10 real agents and real execution states', () => {
    const onSelect = vi.fn()
    render(
      <AgentWorkflowVisualizer
        agentStatuses={{
          product_profiler: 'COMPLETED',
          location_recommender: 'COMPLETED',
          cultural_analyst: 'RUNNING',
          geo_intelligence: 'FAILED',
        }}
        currentStage="cultural_analyst"
        onSelectAgent={onSelect}
      />,
    )

    expect(screen.getByTestId('agent-workflow-visualizer')).toBeInTheDocument()
    expect(screen.getByText('10 Agents')).toBeInTheDocument()
    expect(screen.getByText('2 Completed')).toBeInTheDocument()
    expect(screen.getByText('1 Running')).toBeInTheDocument()
    expect(screen.getByText('1 Failed')).toBeInTheDocument()
    expect(screen.getByText('6 Pending')).toBeInTheDocument()

    // Select Business Growth Optimizer node and inspect dependencies
    fireEvent.click(screen.getByText('Business Growth Optimizer'))
    expect(onSelect).toHaveBeenCalledWith('business_growth_optimizer')
    expect(screen.getByText(/Synthesizes pricing, unit economics/i)).toBeInTheDocument()
  })

  it('renders Strategy A/B analytics charts strictly from backend data', () => {
    render(
      <>
        <MarketComparisonBarChart
          recommendations={[
            { location: 'Singapore', rank: 1, overall_suitability_score: 0.78, evidence_coverage: 0.55 },
            { location: 'Japan', rank: 2, overall_suitability_score: 0.71, evidence_coverage: 0.42 },
          ]}
        />
        <FinancialEconomicsChart
          landedCost={{
            source_currency: 'CNY',
            unit_manufacturing_cost: 17430,
            wholesale_reference_price: 26000,
            retail_reference_price: 38000,
            export_net_margin_verified: false,
          }}
        />
        <OpportunityPortfolioChart
          tracks={[
            { track_key: 'LOCATION_INSPIRED_COLLECTION', title: 'Local-Inspired Collection', rank: 1, composite_score: 0.84, suitability: 'HIGH' },
          ]}
        />
      </>,
    )

    expect(screen.getByTestId('market-comparison-chart')).toBeInTheDocument()
    expect(screen.getByTestId('financial-economics-chart')).toBeInTheDocument()
    expect(screen.getByText(/Ex-Factory Spread Only/i)).toBeInTheDocument()
    expect(screen.getByTestId('opportunity-portfolio-chart')).toBeInTheDocument()
  })

  it('renders AmbientStage CSS fallback cleanly in headless environments and keeps HUD motion children visible', () => {
    render(
      <>
        <AmbientStage />
        <CinematicReveal>
          <div className="hud-panel hud-corners">Revealed HUD Panel</div>
        </CinematicReveal>
        <HudStaggerGrid>
          <HudStaggerItem enableTilt>
            <span>Stagger Item A</span>
          </HudStaggerItem>
        </HudStaggerGrid>
        <SpringInteractive>
          <button type="button">Spring Action</button>
        </SpringInteractive>
      </>,
    )

    expect(screen.getByTestId('ambient-stage-backdrop')).toBeInTheDocument()
    expect(screen.getByText('Revealed HUD Panel')).toBeVisible()
    expect(screen.getByText('Stagger Item A')).toBeVisible()
    expect(screen.getByRole('button', { name: 'Spring Action' })).toBeVisible()
  })
})

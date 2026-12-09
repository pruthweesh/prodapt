import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import { StatusBadge } from '../components/common/StatusBadge'

describe('StatusBadge', () => {
  it('renders COMPLETED status', () => {
    render(<StatusBadge value="COMPLETED" />)
    const badge = screen.getByText('COMPLETED')
    expect(badge).toBeInTheDocument()
    expect(badge.className).toContain('emerald')
  })

  it('renders RUNNING status with pulse dot', () => {
    const { container } = render(<StatusBadge value="RUNNING" />)
    expect(screen.getByText('RUNNING')).toBeInTheDocument()
    // The parent span contains a pulse dot sibling
    expect(container.querySelector('.animate-pulse')).toBeTruthy()
  })

  it('renders FAILED status with rose styles', () => {
    render(<StatusBadge value="FAILED" />)
    const badge = screen.getByText('FAILED')
    expect(badge).toBeInTheDocument()
    expect(badge.className).toContain('rose')
  })

  it('renders PENDING status with amber styles', () => {
    render(<StatusBadge value="PENDING" />)
    const badge = screen.getByText('PENDING')
    expect(badge).toBeInTheDocument()
    expect(badge.className).toContain('amber')
  })

  it('renders CANCELLED status with slate styles', () => {
    render(<StatusBadge value="CANCELLED" />)
    const badge = screen.getByText('CANCELLED')
    expect(badge).toBeInTheDocument()
    expect(badge.className).toContain('slate')
  })

  it('renders SKIPPED status', () => {
    render(<StatusBadge value="SKIPPED" />)
    expect(screen.getByText('SKIPPED')).toBeInTheDocument()
  })

  it('converts underscores to spaces in display', () => {
    render(<StatusBadge value="INSUFFICIENT_EVIDENCE" />)
    expect(screen.getByText('INSUFFICIENT EVIDENCE')).toBeInTheDocument()
  })

  it('handles null value gracefully', () => {
    render(<StatusBadge value={null} />)
    expect(screen.getByText('UNKNOWN')).toBeInTheDocument()
  })

  it('renders LIVE_LLM and CACHED_LLM with distinct labels and colors', () => {
    render(
      <div>
        <StatusBadge value="LIVE_LLM" />
        <StatusBadge value="CACHED_LLM" />
      </div>,
    )
    const liveBadge = screen.getByText('LIVE LLM')
    const cachedBadge = screen.getByText('CACHED LLM')
    expect(liveBadge).toBeInTheDocument()
    expect(cachedBadge).toBeInTheDocument()
    expect(liveBadge.className).toContain('E8F5EF')
    expect(cachedBadge.className).toContain('cyan')
  })

  it('applies custom className', () => {
    const { container } = render(<StatusBadge value="COMPLETED" className="custom-class" />)
    expect(container.firstChild.className).toContain('custom-class')
  })
})

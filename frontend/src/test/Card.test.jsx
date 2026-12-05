import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import { Card, EmptyState, ErrorBanner, LoadingState } from '../components/common/Card'

describe('ErrorBanner', () => {
  it('renders with role="alert" when message is provided', () => {
    render(<ErrorBanner message="Test error occurred" />)
    const banner = screen.getByRole('alert')
    expect(banner).toBeInTheDocument()
    expect(banner).toHaveTextContent('Test error occurred')
  })

  it('renders nothing when message is null', () => {
    const { container } = render(<ErrorBanner message={null} />)
    expect(container.firstChild).toBeNull()
  })

  it('renders nothing when message is empty string', () => {
    const { container } = render(<ErrorBanner message="" />)
    expect(container.firstChild).toBeNull()
  })
})

describe('EmptyState', () => {
  it('renders title', () => {
    render(<EmptyState title="No items found" />)
    expect(screen.getByText('No items found')).toBeInTheDocument()
  })

  it('renders description when provided', () => {
    render(<EmptyState title="Empty" description="Nothing here yet" />)
    expect(screen.getByText('Nothing here yet')).toBeInTheDocument()
  })

  it('renders action when provided', () => {
    render(<EmptyState title="Empty" action={<button>Add Item</button>} />)
    expect(screen.getByRole('button', { name: 'Add Item' })).toBeInTheDocument()
  })
})

describe('LoadingState', () => {
  it('renders default label', () => {
    render(<LoadingState />)
    expect(screen.getByText('Loading…')).toBeInTheDocument()
  })

  it('renders custom label', () => {
    render(<LoadingState label="Fetching data…" />)
    expect(screen.getByText('Fetching data…')).toBeInTheDocument()
  })
})

describe('Card', () => {
  it('renders children', () => {
    render(<Card><p>Card content</p></Card>)
    expect(screen.getByText('Card content')).toBeInTheDocument()
  })

  it('renders title when provided', () => {
    render(<Card title="My Card"><p>Content</p></Card>)
    expect(screen.getByText('My Card')).toBeInTheDocument()
  })

  it('renders subtitle when provided', () => {
    render(<Card title="Card" subtitle="Subtitle text"><p>Content</p></Card>)
    expect(screen.getByText('Subtitle text')).toBeInTheDocument()
  })

  it('renders action when provided', () => {
    render(<Card title="Card" action={<button>Action</button>}><p>Content</p></Card>)
    expect(screen.getByRole('button', { name: 'Action' })).toBeInTheDocument()
  })
})

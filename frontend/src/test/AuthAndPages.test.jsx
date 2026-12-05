import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'

const mockUseAuth = vi.fn()
const mockUseWorkspace = vi.fn()
const mockSubmitContactInquiry = vi.fn()
const mockChangePassword = vi.fn()
const mockListKnowledgeBases = vi.fn()
const mockCreateKnowledgeBase = vi.fn()
const mockListKnowledgeDocuments = vi.fn()
const mockSearchKnowledge = vi.fn()

vi.mock('../context/AuthContext', () => ({
  useAuth: () => mockUseAuth(),
  useOptionalAuth: () => mockUseAuth(),
  AuthProvider: ({ children }) => children,
}))

vi.mock('../context/WorkspaceContext', () => ({
  useWorkspace: () => mockUseWorkspace(),
  WorkspaceProvider: ({ children }) => children,
}))

vi.mock('../api/endpoints', () => ({
  submitContactInquiry: (...args) => mockSubmitContactInquiry(...args),
  changePassword: (...args) => mockChangePassword(...args),
  listKnowledgeBases: (...args) => mockListKnowledgeBases(...args),
  createKnowledgeBase: (...args) => mockCreateKnowledgeBase(...args),
  listKnowledgeDocuments: (...args) => mockListKnowledgeDocuments(...args),
  uploadKnowledgeDocument: vi.fn(),
  searchKnowledge: (...args) => mockSearchKnowledge(...args),
}))

import { ProtectedRoute } from '../components/auth/ProtectedRoute'
import { AppShell } from '../components/layout/AppShell'
import { ForgotPasswordPage } from '../pages/auth/ForgotPasswordPage'
import { LoginPage } from '../pages/auth/LoginPage'
import { SignupPage } from '../pages/auth/SignupPage'
import { KnowledgeBasePage } from '../pages/KnowledgeBasePage'
import { ProfilePage } from '../pages/ProfilePage'
import { ContactPage } from '../pages/public/ContactPage'
import { FeaturesPage } from '../pages/public/FeaturesPage'
import { LandingPage } from '../pages/public/LandingPage'
import { SettingsPage } from '../pages/SettingsPage'

describe('Public, Auth, Profile, Settings & Knowledge Base Pages', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    mockUseAuth.mockReturnValue({
      user: null,
      settings: null,
      loading: false,
      isAuthenticated: false,
      login: vi.fn(),
      register: vi.fn(),
      logout: vi.fn(),
      updateProfile: vi.fn(),
      updateSettings: vi.fn(),
    })
    mockUseWorkspace.mockReturnValue({
      products: [],
      jobs: [],
      addToast: vi.fn(),
    })
  })

  it('renders public landing page with official logo and Create Free Workspace CTA for signed-out visitors', () => {
    render(
      <MemoryRouter>
        <LandingPage />
      </MemoryRouter>,
    )
    expect(screen.getByText(/Launch products into new regional markets with evidence-backed insights/i)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /Create Free Workspace/i })).toHaveAttribute('href', '/signup')
    expect(screen.getAllByAltText(/Prodapt/i)[0]).toHaveAttribute('src', '/brand/prodapt-logo.png')
  })

  it('submits contact inquiry cleanly on ContactPage', async () => {
    mockSubmitContactInquiry.mockResolvedValueOnce({ message: 'Thank you — received!' })
    render(
      <MemoryRouter>
        <ContactPage />
      </MemoryRouter>,
    )
    fireEvent.change(screen.getByLabelText(/Full Name/i), { target: { value: 'Priya Nair' } })
    fireEvent.change(screen.getByLabelText(/Work Email/i), { target: { value: 'priya@spice.in' } })
    fireEvent.change(screen.getByLabelText(/Message/i), {
      target: { value: 'Looking for South India launch analytics across retail outlets.' },
    })
    fireEvent.click(screen.getByRole('button', { name: /Send Message/i }))

    expect(await screen.findByText(/Message Submitted/i)).toBeInTheDocument()
    expect(mockSubmitContactInquiry).toHaveBeenCalledWith(
      expect.objectContaining({ name: 'Priya Nair', email: 'priya@spice.in' }),
    )
  })

  it('redirects unauthenticated access away from ProtectedRoute to /login', () => {
    render(
      <MemoryRouter initialEntries={['/dashboard']}>
        <Routes>
          <Route
            path="/dashboard"
            element={
              <ProtectedRoute>
                <div>Private Dashboard Content</div>
              </ProtectedRoute>
            }
          />
          <Route path="/login" element={<div>Login Screen Target</div>} />
        </Routes>
      </MemoryRouter>,
    )
    expect(screen.getByText('Login Screen Target')).toBeInTheDocument()
    expect(screen.queryByText('Private Dashboard Content')).not.toBeInTheDocument()
  })

  it('calls login on valid LoginPage submission and signup enforces password match', async () => {
    const loginFn = vi.fn().mockResolvedValueOnce({ user: { id: 'u1' } })
    const registerFn = vi.fn().mockResolvedValueOnce({ user: { id: 'u2' } })
    mockUseAuth.mockReturnValue({
      user: null,
      settings: null,
      loading: false,
      isAuthenticated: false,
      login: loginFn,
      register: registerFn,
    })

    const { unmount } = render(
      <MemoryRouter>
        <LoginPage />
      </MemoryRouter>,
    )
    fireEvent.change(screen.getByLabelText(/Email Address/i), { target: { value: 'user@prodapt.ai' } })
    fireEvent.change(screen.getByLabelText(/^Password$/i), { target: { value: 'Pass1234!' } })
    expect(screen.queryByText(/Access your products, 10-agent pipelines/i)).not.toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: /Sign In/i }))

    await waitFor(() => {
      expect(loginFn).toHaveBeenCalledWith({ email: 'user@prodapt.ai', password: 'Pass1234!' })
    })
    unmount()

    render(
      <MemoryRouter>
        <SignupPage />
      </MemoryRouter>,
    )
    expect(
      screen.queryByText(/Start profiling products and generating regional expansion strategies/i),
    ).not.toBeInTheDocument()
    fireEvent.change(screen.getByLabelText(/Full Name/i), { target: { value: 'Ananya Rao' } })
    fireEvent.change(screen.getByLabelText(/Work Email/i), { target: { value: 'ananya@prodapt.ai' } })
    fireEvent.change(screen.getByLabelText(/^Password$/i), { target: { value: 'SecretPass1!' } })
    fireEvent.change(screen.getByLabelText(/Confirm Password/i), { target: { value: 'Mismatch2!' } })
    fireEvent.click(screen.getByRole('button', { name: /Create Account/i }))

    expect(await screen.findByText(/Passwords do not match/i)).toBeInTheDocument()
    expect(registerFn).not.toHaveBeenCalled()
  })

  it('saves profile updates and password changes on ProfilePage', async () => {
    const updateProfile = vi.fn().mockResolvedValueOnce({})
    mockChangePassword.mockResolvedValueOnce({ message: 'Password changed successfully.' })
    mockUseAuth.mockReturnValue({
      user: {
        id: 'u1',
        email: 'ananya@prodapt.ai',
        full_name: 'Ananya Rao',
        company_name: 'Kaveri',
        job_title: 'Founder',
        bio: '',
        is_active: true,
        created_at: '2026-12-01T10:00:00Z',
        last_login_at: '2026-12-02T10:00:00Z',
      },
      isAuthenticated: true,
      loading: false,
      updateProfile,
    })

    render(
      <MemoryRouter>
        <ProfilePage />
      </MemoryRouter>,
    )

    fireEvent.change(screen.getByLabelText(/Company/i), { target: { value: 'Kaveri Organics' } })
    fireEvent.click(screen.getByRole('button', { name: /Save Profile/i }))
    await waitFor(() => {
      expect(updateProfile).toHaveBeenCalledWith(
        expect.objectContaining({ full_name: 'Ananya Rao', company_name: 'Kaveri Organics' }),
      )
    })

    fireEvent.change(screen.getByLabelText(/Current Password/i), { target: { value: 'OldPass123!' } })
    fireEvent.change(screen.getByLabelText(/^New Password$/i), { target: { value: 'NewPass456!' } })
    fireEvent.change(screen.getByLabelText(/Confirm New Password/i), { target: { value: 'NewPass456!' } })
    fireEvent.click(screen.getByRole('button', { name: /Update Password/i }))
    expect(await screen.findByText(/Password changed successfully/i)).toBeInTheDocument()
  })

  it('persists workspace settings on SettingsPage', async () => {
    const updateSettings = vi.fn().mockResolvedValueOnce({ theme: 'dark', default_currency: 'USD' })
    mockUseAuth.mockReturnValue({
      user: { id: 'u1', email: 'ananya@prodapt.ai', full_name: 'Ananya Rao' },
      settings: {
        theme: 'light',
        email_notifications: true,
        pipeline_alerts: true,
        default_target_state: 'Karnataka',
        default_currency: 'INR',
        compact_mode: false,
        data_retention_opt_in: true,
      },
      isAuthenticated: true,
      loading: false,
      updateSettings,
    })

    render(
      <MemoryRouter>
        <SettingsPage />
      </MemoryRouter>,
    )

    fireEvent.change(screen.getByLabelText(/Theme Preference/i), { target: { value: 'dark' } })
    fireEvent.change(screen.getByLabelText(/Default Currency Code/i), { target: { value: 'usd' } })
    fireEvent.click(screen.getByRole('button', { name: /Save Settings/i }))

    await waitFor(() => {
      expect(updateSettings).toHaveBeenCalledWith(
        expect.objectContaining({ theme: 'dark', default_currency: 'USD' }),
      )
    })
  })

  it('loads and creates private Knowledge Bases on KnowledgeBasePage', async () => {
    mockListKnowledgeBases.mockResolvedValueOnce([
      {
        id: 'kb-1',
        name: 'shared-kb-a',
        display_name: 'Shared Regional KB',
        knowledge_type: 'KB_A',
        document_count: 2,
      },
    ])
    mockListKnowledgeDocuments.mockResolvedValue({ knowledge_base_id: 'kb-1', documents: [] })
    mockCreateKnowledgeBase.mockResolvedValueOnce({
      id: 'kb-2',
      name: 'custom-kb',
      display_name: 'Apparel Field Notes',
      knowledge_type: 'KB_B',
      document_count: 0,
    })

    render(
      <MemoryRouter>
        <KnowledgeBasePage />
      </MemoryRouter>,
    )

    expect(await screen.findByText('Shared Regional KB')).toBeInTheDocument()
    fireEvent.change(screen.getByLabelText(/Display Name/i), { target: { value: 'Apparel Field Notes' } })
    fireEvent.click(screen.getByRole('button', { name: /Create Knowledge Base/i }))

    expect(await screen.findByText('Apparel Field Notes')).toBeInTheDocument()
    expect(mockCreateKnowledgeBase).toHaveBeenCalledWith(
      expect.objectContaining({ display_name: 'Apparel Field Notes' }),
    )
  })

  it('renders forgot password and features pages cleanly', () => {
    const { unmount } = render(
      <MemoryRouter>
        <ForgotPasswordPage />
      </MemoryRouter>,
    )
    expect(screen.getByText(/Reset your password/i)).toBeInTheDocument()
    unmount()

    render(
      <MemoryRouter>
        <FeaturesPage />
      </MemoryRouter>,
    )
    expect(screen.getByText(/All 10 Business-Analysis Agents/i)).toBeInTheDocument()
    expect(screen.getByText('Product Profiler')).toBeInTheDocument()
    expect(screen.getByText('Business Growth Optimizer')).toBeInTheDocument()
  })

  it('omits API Online from AppShell header and exposes diagnostics on SettingsPage', () => {
    mockUseAuth.mockReturnValue({
      user: { id: 'u1', email: 'ananya@prodapt.ai', full_name: 'Ananya Rao' },
      settings: { theme: 'light' },
      isAuthenticated: true,
      loading: false,
      logout: vi.fn(),
      updateSettings: vi.fn(),
    })
    mockUseWorkspace.mockReturnValue({
      products: [],
      jobs: [],
      toasts: [],
      apiHealth: 'ok',
      serviceHealth: { database: 'ok', redis: 'ok', celery_registered_tasks: ['a', 'b'] },
      refreshHealth: vi.fn(),
      dismissToast: vi.fn(),
      addToast: vi.fn(),
    })

    const { unmount } = render(
      <MemoryRouter>
        <AppShell>
          <div>Child Content</div>
        </AppShell>
      </MemoryRouter>,
    )
    expect(screen.queryByText(/API Online/i)).not.toBeInTheDocument()
    expect(screen.getAllByAltText(/Prodapt/i)[0]).toHaveAttribute('src', '/brand/prodapt-logo.png')
    unmount()

    render(
      <MemoryRouter>
        <SettingsPage />
      </MemoryRouter>,
    )
    fireEvent.click(screen.getByRole('button', { name: /Show System Diagnostics/i }))
    expect(screen.getByText('Connected')).toBeInTheDocument()
  })
})

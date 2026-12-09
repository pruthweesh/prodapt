import { MotionConfig } from 'framer-motion'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { ProtectedRoute } from './components/auth/ProtectedRoute'
import { AppShell } from './components/layout/AppShell'
import { AuthProvider } from './context/AuthContext'
import { WorkspaceProvider } from './context/WorkspaceContext'
import { AgentsExplorerPage } from './pages/AgentsExplorerPage'
import { ForgotPasswordPage } from './pages/auth/ForgotPasswordPage'
import { LoginPage } from './pages/auth/LoginPage'
import { ResetPasswordPage } from './pages/auth/ResetPasswordPage'
import { SignupPage } from './pages/auth/SignupPage'
import { CopilotPage } from './pages/CopilotPage'
import { DashboardPage } from './pages/DashboardPage'
import { KnowledgeBasePage } from './pages/KnowledgeBasePage'
import { LocationsPage } from './pages/LocationsPage'
import { MarketExpansionPage } from './pages/MarketExpansionPage'
import { PipelinePage } from './pages/PipelinePage'
import { PlaybookPage } from './pages/PlaybookPage'
import { ProductProfilerPage } from './pages/ProductProfilerPage'
import { ProfilePage } from './pages/ProfilePage'
import { SettingsPage } from './pages/SettingsPage'
import { ContactPage } from './pages/public/ContactPage'
import { FeaturesPage } from './pages/public/FeaturesPage'
import { HowItWorksPage } from './pages/public/HowItWorksPage'
import { LandingPage } from './pages/public/LandingPage'
import { PrivacyPage, TermsPage } from './pages/public/LegalPages'

function ProtectedWorkspace({ children }) {
  return (
    <ProtectedRoute>
      <AppShell>{children}</AppShell>
    </ProtectedRoute>
  )
}

export function AppRoutes() {
  return (
    <Routes>
      {/* Public marketing, legal & authentication routes */}
      <Route path="/" element={<LandingPage />} />
      <Route path="/features" element={<FeaturesPage />} />
      <Route path="/how-it-works" element={<HowItWorksPage />} />
      <Route path="/contact" element={<ContactPage />} />
      <Route path="/terms" element={<TermsPage />} />
      <Route path="/privacy" element={<PrivacyPage />} />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/signup" element={<SignupPage />} />
      <Route path="/forgot-password" element={<ForgotPasswordPage />} />
      <Route path="/reset-password" element={<ResetPasswordPage />} />

      {/* Authenticated SaaS workspace routes */}
      <Route
        path="/dashboard"
        element={
          <ProtectedWorkspace>
            <DashboardPage />
          </ProtectedWorkspace>
        }
      />
      <Route
        path="/products"
        element={
          <ProtectedWorkspace>
            <ProductProfilerPage />
          </ProtectedWorkspace>
        }
      />
      <Route
        path="/expand"
        element={
          <ProtectedWorkspace>
            <MarketExpansionPage />
          </ProtectedWorkspace>
        }
      />
      <Route
        path="/locations"
        element={
          <ProtectedWorkspace>
            <LocationsPage />
          </ProtectedWorkspace>
        }
      />
      <Route
        path="/pipeline"
        element={
          <ProtectedWorkspace>
            <PipelinePage />
          </ProtectedWorkspace>
        }
      />
      <Route
        path="/agents"
        element={
          <ProtectedWorkspace>
            <AgentsExplorerPage />
          </ProtectedWorkspace>
        }
      />
      <Route
        path="/playbook"
        element={
          <ProtectedWorkspace>
            <PlaybookPage />
          </ProtectedWorkspace>
        }
      />
      <Route
        path="/copilot"
        element={
          <ProtectedWorkspace>
            <CopilotPage />
          </ProtectedWorkspace>
        }
      />
      <Route
        path="/knowledge"
        element={
          <ProtectedWorkspace>
            <KnowledgeBasePage />
          </ProtectedWorkspace>
        }
      />
      <Route
        path="/profile"
        element={
          <ProtectedWorkspace>
            <ProfilePage />
          </ProtectedWorkspace>
        }
      />
      <Route
        path="/settings"
        element={
          <ProtectedWorkspace>
            <SettingsPage />
          </ProtectedWorkspace>
        }
      />

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}

export default function App() {
  return (
    <MotionConfig reducedMotion="user">
      <BrowserRouter>
        <AuthProvider>
          <WorkspaceProvider>
            <AppRoutes />
          </WorkspaceProvider>
        </AuthProvider>
      </BrowserRouter>
    </MotionConfig>
  )
}

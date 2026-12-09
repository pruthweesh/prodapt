import { useState } from 'react'
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom'
import { Eye, EyeOff, LogIn, ShieldCheck } from 'lucide-react'
import { extractErrorMessage } from '../../api/client'
import { BrandLogo } from '../../components/common/BrandLogo'
import { ErrorBanner } from '../../components/common/Card'
import { PublicLayout } from '../../components/layout/PublicLayout'
import { useAuth } from '../../context/AuthContext'

export function LoginPage() {
  const { login, isAuthenticated } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const redirectTo = location.state?.from?.pathname || '/dashboard'

  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [error, setError] = useState(null)
  const [submitting, setSubmitting] = useState(false)

  if (isAuthenticated) {
    return <Navigate to={redirectTo} replace />
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (submitting) return
    setError(null)
    if (!email.trim() || !password) {
      setError('Email and password are required.')
      return
    }
    setSubmitting(true)
    try {
      await login({ email: email.trim(), password })
      navigate(redirectTo, { replace: true })
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <PublicLayout>
      <div className="mx-auto max-w-md px-4 py-14 sm:px-6 animate-fade-up">
        <div className="glass-panel rounded-2xl p-8 shadow-lg">
          <div className="mb-5 flex items-center justify-between">
            <BrandLogo size="md" asLink={false} />
            <span className="inline-flex items-center gap-1 rounded-full border border-[#B7DFCE] bg-[#E8F5EF] px-2.5 py-0.5 text-[10px] font-semibold text-[#064B3C]">
              <ShieldCheck className="size-3 text-[#087A5B]" aria-hidden="true" />
              Workspace Auth
            </span>
          </div>
          <h1 className="text-xl font-bold tracking-tight text-[#07372F]">Sign in to Prodapt</h1>
          <p className="mt-1 text-xs text-[#64756D]">
            Access your private product profiles, 10-agent expansion pipelines, and playbooks.
          </p>

          <form onSubmit={handleSubmit} className="mt-6 space-y-4">
            <ErrorBanner message={error} />

            <div>
              <label htmlFor="login-email" className="block text-xs font-medium text-[#172923]">
                Email Address
              </label>
              <input
                id="login-email"
                type="email"
                autoComplete="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@company.com"
                className="input-control mt-1 w-full px-3 py-2 text-sm"
              />
            </div>

            <div>
              <div className="flex items-center justify-between">
                <label htmlFor="login-password" className="block text-xs font-medium text-[#172923]">
                  Password
                </label>
                <Link to="/forgot-password" className="text-xs font-medium text-[#087A5B] hover:underline">
                  Forgot password?
                </Link>
              </div>
              <div className="relative mt-1">
                <input
                  id="login-password"
                  type={showPassword ? 'text' : 'password'}
                  autoComplete="current-password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="input-control w-full px-3 py-2 pr-10 text-sm"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((prev) => !prev)}
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                  className="absolute inset-y-0 right-2.5 flex items-center text-[#64756D] hover:text-[#172923]"
                >
                  {showPassword ? <EyeOff className="size-4" /> : <Eye className="size-4" />}
                </button>
              </div>
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="btn-primary flex w-full items-center justify-center gap-2 px-4 py-2.5 text-sm disabled:opacity-60"
            >
              <LogIn className="size-4" aria-hidden="true" />
              {submitting ? 'Signing in…' : 'Sign In'}
            </button>
          </form>

          <p className="mt-6 text-center text-xs text-[#64756D]">
            New to Prodapt?{' '}
            <Link to="/signup" className="font-semibold text-[#087A5B] hover:underline">
              Create an account
            </Link>
          </p>
        </div>
      </div>
    </PublicLayout>
  )
}

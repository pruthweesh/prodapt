import { useState } from 'react'
import { Link, Navigate, useNavigate } from 'react-router-dom'
import { Sparkles, UserPlus } from 'lucide-react'
import { extractErrorMessage } from '../../api/client'
import { BrandLogo } from '../../components/common/BrandLogo'
import { ErrorBanner } from '../../components/common/Card'
import { PublicLayout } from '../../components/layout/PublicLayout'
import { useAuth } from '../../context/AuthContext'

export function SignupPage() {
  const { register, isAuthenticated } = useAuth()
  const navigate = useNavigate()

  const [form, setForm] = useState({
    full_name: '',
    email: '',
    company_name: '',
    job_title: '',
    password: '',
    confirm_password: '',
  })
  const [error, setError] = useState(null)
  const [submitting, setSubmitting] = useState(false)

  if (isAuthenticated) {
    return <Navigate to="/dashboard" replace />
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (submitting) return
    setError(null)

    if (form.full_name.trim().length < 2) {
      setError('Full name must be at least 2 characters.')
      return
    }
    if (form.password.length < 8) {
      setError('Password must be at least 8 characters long.')
      return
    }
    if (form.password !== form.confirm_password) {
      setError('Passwords do not match.')
      return
    }

    setSubmitting(true)
    try {
      await register({
        email: form.email.trim(),
        full_name: form.full_name.trim(),
        password: form.password,
        company_name: form.company_name.trim() || null,
        job_title: form.job_title.trim() || null,
      })
      navigate('/dashboard', { replace: true })
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <PublicLayout>
      <div className="mx-auto max-w-md px-4 py-12 sm:px-6 animate-fade-up">
        <div className="glass-panel rounded-2xl p-8 shadow-lg">
          <div className="mb-5 flex items-center justify-between">
            <BrandLogo size="md" asLink={false} />
            <span className="inline-flex items-center gap-1 rounded-full border border-[#B7DFCE] bg-[#E8F5EF] px-2.5 py-0.5 text-[10px] font-semibold text-[#064B3C]">
              <Sparkles className="size-3 text-[#087A5B]" aria-hidden="true" />
              Free Workspace
            </span>
          </div>
          <h1 className="text-xl font-bold tracking-tight text-[#07372F]">
            Create your Prodapt workspace
          </h1>

          <form onSubmit={handleSubmit} className="mt-6 space-y-4">
            <ErrorBanner message={error} />

            <div>
              <label htmlFor="signup-name" className="block text-xs font-medium text-slate-700">
                Full Name
              </label>
              <input
                id="signup-name"
                type="text"
                required
                value={form.full_name}
                onChange={(e) => setForm((p) => ({ ...p, full_name: e.target.value }))}
                placeholder="Ananya Rao"
                className="input-control mt-1 w-full px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label htmlFor="signup-email" className="block text-xs font-medium text-slate-700">
                Work Email
              </label>
              <input
                id="signup-email"
                type="email"
                autoComplete="email"
                required
                value={form.email}
                onChange={(e) => setForm((p) => ({ ...p, email: e.target.value }))}
                placeholder="ananya@company.com"
                className="input-control mt-1 w-full px-3 py-2 text-sm"
              />
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <label htmlFor="signup-company" className="block text-xs font-medium text-slate-700">
                  Company (Optional)
                </label>
                <input
                  id="signup-company"
                  type="text"
                  value={form.company_name}
                  onChange={(e) => setForm((p) => ({ ...p, company_name: e.target.value }))}
                  className="input-control mt-1 w-full px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label htmlFor="signup-role" className="block text-xs font-medium text-slate-700">
                  Role (Optional)
                </label>
                <input
                  id="signup-role"
                  type="text"
                  value={form.job_title}
                  onChange={(e) => setForm((p) => ({ ...p, job_title: e.target.value }))}
                  placeholder="Product Lead"
                  className="input-control mt-1 w-full px-3 py-2 text-sm"
                />
              </div>
            </div>

            <div>
              <label htmlFor="signup-password" className="block text-xs font-medium text-slate-700">
                Password
              </label>
              <input
                id="signup-password"
                type="password"
                autoComplete="new-password"
                required
                value={form.password}
                onChange={(e) => setForm((p) => ({ ...p, password: e.target.value }))}
                placeholder="Min 8 chars, include number or symbol"
                className="input-control mt-1 w-full px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label htmlFor="signup-confirm" className="block text-xs font-medium text-slate-700">
                Confirm Password
              </label>
              <input
                id="signup-confirm"
                type="password"
                autoComplete="new-password"
                required
                value={form.confirm_password}
                onChange={(e) => setForm((p) => ({ ...p, confirm_password: e.target.value }))}
                className="input-control mt-1 w-full px-3 py-2 text-sm"
              />
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="btn-primary flex w-full items-center justify-center gap-2 px-4 py-2.5 text-sm disabled:opacity-60"
            >
              <UserPlus className="size-4" aria-hidden="true" />
              {submitting ? 'Creating account…' : 'Create Account'}
            </button>

            <p className="text-[11px] leading-relaxed text-[#64756D]">
              By creating an account, you agree to the{' '}
              <Link to="/terms" className="text-[#087A5B] hover:underline">
                Terms of Service
              </Link>{' '}
              and{' '}
              <Link to="/privacy" className="text-[#087A5B] hover:underline">
                Privacy Policy
              </Link>
              .
            </p>
          </form>

          <p className="mt-5 text-center text-xs text-[#64756D]">
            Already have an account?{' '}
            <Link to="/login" className="font-semibold text-[#087A5B] hover:underline">
              Sign in
            </Link>
          </p>
        </div>
      </div>
    </PublicLayout>
  )
}

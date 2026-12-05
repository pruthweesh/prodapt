import { useState } from 'react'
import { Link } from 'react-router-dom'
import { CheckCircle2, KeyRound } from 'lucide-react'
import { extractErrorMessage } from '../../api/client'
import { forgotPassword } from '../../api/endpoints'
import { ErrorBanner } from '../../components/common/Card'
import { PublicLayout } from '../../components/layout/PublicLayout'

export function ForgotPasswordPage() {
  const [email, setEmail] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState(null)
  const [doneMessage, setDoneMessage] = useState(null)

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (submitting) return
    setError(null)
    setSubmitting(true)
    try {
      const res = await forgotPassword({ email: email.trim() })
      setDoneMessage(res.message)
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <PublicLayout>
      <div className="mx-auto max-w-md px-4 py-16 sm:px-6">
        <div className="rounded-2xl border border-[#DCE8E1] bg-white p-8 shadow-sm">
          <h1 className="text-xl font-bold text-[#07372F]">Reset your password</h1>
          <p className="mt-1 text-xs text-[#64756D]">
            Enter your account email to receive reset instructions.
          </p>

          {doneMessage ? (
            <div className="mt-6 space-y-4">
              <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-4 text-xs text-emerald-900">
                <div className="flex items-center gap-2 font-semibold">
                  <CheckCircle2 className="size-4 text-emerald-600" aria-hidden="true" />
                  <span>Check your email</span>
                </div>
                <p className="mt-1.5 leading-relaxed">{doneMessage}</p>
              </div>
              <Link
                to="/reset-password"
                className="block w-full rounded-lg border border-[#B7DFCE] bg-[#E8F5EF] px-4 py-2 text-center text-xs font-semibold text-[#064B3C] hover:bg-[#d8efe4]"
              >
                Have a reset token? Enter it here
              </Link>
            </div>
          ) : (
            <form onSubmit={handleSubmit} className="mt-6 space-y-4">
              <ErrorBanner message={error} />
              <div>
                <label htmlFor="forgot-email" className="block text-xs font-medium text-slate-700">
                  Account Email
                </label>
                <input
                  id="forgot-email"
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-[#cadbd2] px-3 py-2 text-sm focus:border-[#087A5B] focus:outline-none focus:ring-2 focus:ring-[#087A5B]/20"
                />
              </div>
              <button
                type="submit"
                disabled={submitting}
                className="flex w-full items-center justify-center gap-2 rounded-lg bg-[#087A5B] px-4 py-2.5 text-sm font-semibold text-white hover:bg-[#06634A] disabled:opacity-60"
              >
                <KeyRound className="size-4" aria-hidden="true" />
                {submitting ? 'Submitting…' : 'Send Reset Instructions'}
              </button>
            </form>
          )}

          <p className="mt-6 text-center text-xs text-slate-600">
            Remembered your password?{' '}
            <Link to="/login" className="font-semibold text-[#087A5B] hover:underline">
              Back to Sign In
            </Link>
          </p>
        </div>
      </div>
    </PublicLayout>
  )
}

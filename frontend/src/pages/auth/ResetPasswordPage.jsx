import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { CheckCircle2, LockKeyhole } from 'lucide-react'
import { extractErrorMessage } from '../../api/client'
import { resetPassword } from '../../api/endpoints'
import { ErrorBanner } from '../../components/common/Card'
import { PublicLayout } from '../../components/layout/PublicLayout'

export function ResetPasswordPage() {
  const [searchParams] = useSearchParams()
  const [token, setToken] = useState(() => searchParams.get('token') || '')
  const [newPassword, setNewPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState(null)
  const [successMsg, setSuccessMsg] = useState(null)

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (submitting) return
    setError(null)

    if (!token.trim()) {
      setError('Reset token is required.')
      return
    }
    if (newPassword.length < 8) {
      setError('New password must be at least 8 characters long.')
      return
    }
    if (newPassword !== confirmPassword) {
      setError('Passwords do not match.')
      return
    }

    setSubmitting(true)
    try {
      const res = await resetPassword({ token: token.trim(), new_password: newPassword })
      setSuccessMsg(res.message)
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
          <h1 className="text-xl font-bold text-[#07372F]">Set new password</h1>
          <p className="mt-1 text-xs text-slate-500">
            Paste your recovery token and choose a new strong password.
          </p>

          {successMsg ? (
            <div className="mt-6 space-y-4">
              <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-4 text-xs text-emerald-900">
                <div className="flex items-center gap-2 font-semibold">
                  <CheckCircle2 className="size-4 text-emerald-600" aria-hidden="true" />
                  <span>Password Reset Complete</span>
                </div>
                <p className="mt-1.5">{successMsg}</p>
              </div>
              <Link
                to="/login"
                className="block w-full rounded-lg bg-[#087A5B] px-4 py-2.5 text-center text-xs font-semibold text-white hover:bg-[#06634A]"
              >
                Sign In with New Password
              </Link>
            </div>
          ) : (
            <form onSubmit={handleSubmit} className="mt-6 space-y-4">
              <ErrorBanner message={error} />
              <div>
                <label htmlFor="reset-token" className="block text-xs font-medium text-slate-700">
                  Recovery Token
                </label>
                <input
                  id="reset-token"
                  type="text"
                  required
                  value={token}
                  onChange={(e) => setToken(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-[#cadbd2] px-3 py-2 text-sm font-mono focus:border-[#087A5B] focus:outline-none focus:ring-2 focus:ring-[#087A5B]/20"
                />
              </div>
              <div>
                <label htmlFor="reset-password" className="block text-xs font-medium text-slate-700">
                  New Password
                </label>
                <input
                  id="reset-password"
                  type="password"
                  required
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-[#cadbd2] px-3 py-2 text-sm focus:border-[#087A5B] focus:outline-none focus:ring-2 focus:ring-[#087A5B]/20"
                />
              </div>
              <div>
                <label htmlFor="reset-confirm" className="block text-xs font-medium text-slate-700">
                  Confirm New Password
                </label>
                <input
                  id="reset-confirm"
                  type="password"
                  required
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-[#cadbd2] px-3 py-2 text-sm focus:border-[#087A5B] focus:outline-none focus:ring-2 focus:ring-[#087A5B]/20"
                />
              </div>
              <button
                type="submit"
                disabled={submitting}
                className="flex w-full items-center justify-center gap-2 rounded-lg bg-[#087A5B] px-4 py-2.5 text-sm font-semibold text-white hover:bg-[#06634A] disabled:opacity-60"
              >
                <LockKeyhole className="size-4" aria-hidden="true" />
                {submitting ? 'Updating password…' : 'Update Password'}
              </button>
            </form>
          )}
        </div>
      </div>
    </PublicLayout>
  )
}

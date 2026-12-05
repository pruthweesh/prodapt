import { useEffect, useState } from 'react'
import { CheckCircle2, KeyRound, ShieldCheck, UserCircle2 } from 'lucide-react'
import { extractErrorMessage } from '../api/client'
import { changePassword } from '../api/endpoints'
import { Card, ErrorBanner } from '../components/common/Card'
import { StatusBadge } from '../components/common/StatusBadge'
import { useAuth } from '../context/AuthContext'
import { useWorkspace } from '../context/WorkspaceContext'
import { formatTimestamp } from '../utils/formatters'

export function ProfilePage() {
  const { user, updateProfile } = useAuth()
  const { addToast } = useWorkspace()

  const [profileForm, setProfileForm] = useState({
    full_name: user?.full_name || '',
    company_name: user?.company_name || '',
    job_title: user?.job_title || '',
    bio: user?.bio || '',
  })
  const [profileSaving, setProfileSaving] = useState(false)
  const [profileError, setProfileError] = useState(null)

  const [pwForm, setPwForm] = useState({
    current_password: '',
    new_password: '',
    confirm_password: '',
  })
  const [pwSaving, setPwSaving] = useState(false)
  const [pwError, setPwError] = useState(null)
  const [pwSuccess, setPwSuccess] = useState(null)

  useEffect(() => {
    if (user) {
      setProfileForm({
        full_name: user.full_name || '',
        company_name: user.company_name || '',
        job_title: user.job_title || '',
        bio: user.bio || '',
      })
    }
  }, [user])

  const handleProfileSave = async (e) => {
    e.preventDefault()
    if (profileSaving) return
    setProfileError(null)
    if (profileForm.full_name.trim().length < 2) {
      setProfileError('Full name must be at least 2 characters.')
      return
    }
    setProfileSaving(true)
    try {
      await updateProfile({
        full_name: profileForm.full_name.trim(),
        company_name: profileForm.company_name.trim() || null,
        job_title: profileForm.job_title.trim() || null,
        bio: profileForm.bio.trim() || null,
      })
      addToast('Profile updated.', 'success')
    } catch (err) {
      setProfileError(extractErrorMessage(err))
    } finally {
      setProfileSaving(false)
    }
  }

  const handlePasswordChange = async (e) => {
    e.preventDefault()
    if (pwSaving) return
    setPwError(null)
    setPwSuccess(null)
    if (!pwForm.current_password) {
      setPwError('Enter your current password.')
      return
    }
    if (pwForm.new_password.length < 8) {
      setPwError('New password must be at least 8 characters long.')
      return
    }
    if (pwForm.new_password !== pwForm.confirm_password) {
      setPwError('New passwords do not match.')
      return
    }
    setPwSaving(true)
    try {
      const res = await changePassword({
        current_password: pwForm.current_password,
        new_password: pwForm.new_password,
      })
      setPwSuccess(res.message || 'Password changed successfully.')
      setPwForm({ current_password: '', new_password: '', confirm_password: '' })
      addToast('Password changed. Other sessions were revoked.', 'success')
    } catch (err) {
      setPwError(extractErrorMessage(err))
    } finally {
      setPwSaving(false)
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-[#07372F]">Account Profile</h2>
          <p className="text-xs text-slate-500">
            Manage your personal details, organization context, and account security.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <StatusBadge value={user?.is_active ? 'COMPLETED' : 'PENDING'} />
          <span className="text-xs text-slate-500">
            Joined {formatTimestamp(user?.created_at)}
          </span>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <Card
          className="lg:col-span-2"
          title="Personal & Organization Details"
          subtitle={`Signed in as ${user?.email || '—'}`}
        >
          <form onSubmit={handleProfileSave} className="space-y-4">
            <ErrorBanner message={profileError} />

            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label htmlFor="profile-name" className="block text-xs font-medium text-slate-700">
                  Full Name
                </label>
                <input
                  id="profile-name"
                  type="text"
                  required
                  value={profileForm.full_name}
                  onChange={(e) => setProfileForm((p) => ({ ...p, full_name: e.target.value }))}
                  className="mt-1 w-full rounded-lg border border-[#cadbd2] px-3 py-2 text-sm focus:border-[#087A5B] focus:outline-none focus:ring-2 focus:ring-[#087A5B]/20"
                />
              </div>
              <div>
                <label htmlFor="profile-email" className="block text-xs font-medium text-slate-700">
                  Email (Read-Only)
                </label>
                <input
                  id="profile-email"
                  type="email"
                  readOnly
                  disabled
                  value={user?.email || ''}
                  className="mt-1 w-full rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-500"
                />
              </div>
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label htmlFor="profile-company" className="block text-xs font-medium text-slate-700">
                  Company
                </label>
                <input
                  id="profile-company"
                  type="text"
                  value={profileForm.company_name}
                  onChange={(e) => setProfileForm((p) => ({ ...p, company_name: e.target.value }))}
                  className="mt-1 w-full rounded-lg border border-[#cadbd2] px-3 py-2 text-sm focus:border-[#087A5B] focus:outline-none focus:ring-2 focus:ring-[#087A5B]/20"
                />
              </div>
              <div>
                <label htmlFor="profile-role" className="block text-xs font-medium text-slate-700">
                  Job Title
                </label>
                <input
                  id="profile-role"
                  type="text"
                  value={profileForm.job_title}
                  onChange={(e) => setProfileForm((p) => ({ ...p, job_title: e.target.value }))}
                  className="mt-1 w-full rounded-lg border border-[#cadbd2] px-3 py-2 text-sm focus:border-[#087A5B] focus:outline-none focus:ring-2 focus:ring-[#087A5B]/20"
                />
              </div>
            </div>

            <div>
              <label htmlFor="profile-bio" className="block text-xs font-medium text-slate-700">
                Bio / Expansion Focus
              </label>
              <textarea
                id="profile-bio"
                rows={3}
                value={profileForm.bio}
                onChange={(e) => setProfileForm((p) => ({ ...p, bio: e.target.value }))}
                placeholder="Describe your product lines and target regional expansion goals…"
                className="mt-1 w-full rounded-lg border border-[#cadbd2] px-3 py-2 text-sm focus:border-[#087A5B] focus:outline-none focus:ring-2 focus:ring-[#087A5B]/20"
              />
            </div>

            <div className="flex justify-end">
              <button
                type="submit"
                disabled={profileSaving}
                className="inline-flex items-center gap-2 rounded-lg bg-[#087A5B] px-4 py-2 text-xs font-semibold text-white hover:bg-[#06634A] disabled:opacity-60"
              >
                <UserCircle2 className="size-4" aria-hidden="true" />
                {profileSaving ? 'Saving…' : 'Save Profile'}
              </button>
            </div>
          </form>
        </Card>

        <Card title="Change Password" subtitle="Other active sessions will be signed out">
          <form onSubmit={handlePasswordChange} className="space-y-4">
            <ErrorBanner message={pwError} />
            {pwSuccess && (
              <div className="flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-800">
                <CheckCircle2 className="size-4 shrink-0 text-emerald-600" aria-hidden="true" />
                <span>{pwSuccess}</span>
              </div>
            )}

            <div>
              <label htmlFor="pw-current" className="block text-xs font-medium text-slate-700">
                Current Password
              </label>
              <input
                id="pw-current"
                type="password"
                required
                value={pwForm.current_password}
                onChange={(e) => setPwForm((p) => ({ ...p, current_password: e.target.value }))}
                className="mt-1 w-full rounded-lg border border-[#cadbd2] px-3 py-2 text-sm focus:border-[#087A5B] focus:outline-none focus:ring-2 focus:ring-[#087A5B]/20"
              />
            </div>

            <div>
              <label htmlFor="pw-new" className="block text-xs font-medium text-slate-700">
                New Password
              </label>
              <input
                id="pw-new"
                type="password"
                required
                value={pwForm.new_password}
                onChange={(e) => setPwForm((p) => ({ ...p, new_password: e.target.value }))}
                className="mt-1 w-full rounded-lg border border-[#cadbd2] px-3 py-2 text-sm focus:border-[#087A5B] focus:outline-none focus:ring-2 focus:ring-[#087A5B]/20"
              />
            </div>

            <div>
              <label htmlFor="pw-confirm" className="block text-xs font-medium text-slate-700">
                Confirm New Password
              </label>
              <input
                id="pw-confirm"
                type="password"
                required
                value={pwForm.confirm_password}
                onChange={(e) => setPwForm((p) => ({ ...p, confirm_password: e.target.value }))}
                className="mt-1 w-full rounded-lg border border-[#cadbd2] px-3 py-2 text-sm focus:border-[#087A5B] focus:outline-none focus:ring-2 focus:ring-[#087A5B]/20"
              />
            </div>

            <button
              type="submit"
              disabled={pwSaving}
              className="flex w-full items-center justify-center gap-2 rounded-lg bg-[#087A5B] px-4 py-2 text-xs font-semibold text-white hover:bg-[#06634A] disabled:opacity-60"
            >
              <KeyRound className="size-4" aria-hidden="true" />
              {pwSaving ? 'Updating…' : 'Update Password'}
            </button>

            <div className="flex items-start gap-2 rounded-lg bg-[#F5FAF7] p-3 text-[11px] text-[#64756D]">
              <ShieldCheck className="mt-0.5 size-4 shrink-0 text-[#087A5B]" aria-hidden="true" />
              <span>Last login: {formatTimestamp(user?.last_login_at)}</span>
            </div>
          </form>
        </Card>
      </div>
    </div>
  )
}

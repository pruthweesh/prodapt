import { useEffect, useState } from 'react'
import { Save, SlidersHorizontal } from 'lucide-react'
import { extractErrorMessage } from '../api/client'
import { Card, ErrorBanner } from '../components/common/Card'
import { useAuth } from '../context/AuthContext'
import { useWorkspace } from '../context/WorkspaceContext'

const INDIAN_STATES = [
  '',
  'Karnataka',
  'Maharashtra',
  'Kerala',
  'Tamil Nadu',
  'Telangana',
  'Gujarat',
  'Delhi',
  'Uttar Pradesh',
  'West Bengal',
]

export function SettingsPage() {
  const { settings, updateSettings } = useAuth()
  const { addToast, apiHealth, serviceHealth, refreshHealth } = useWorkspace()
  const [showDiagnostics, setShowDiagnostics] = useState(false)

  const [form, setForm] = useState({
    theme: settings?.theme || 'light',
    email_notifications: settings?.email_notifications ?? true,
    pipeline_alerts: settings?.pipeline_alerts ?? true,
    default_target_state: settings?.default_target_state || '',
    default_currency: settings?.default_currency || 'INR',
    compact_mode: settings?.compact_mode ?? false,
    data_retention_opt_in: settings?.data_retention_opt_in ?? true,
  })
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState(null)

  useEffect(() => {
    if (settings) {
      setForm({
        theme: settings.theme || 'light',
        email_notifications: settings.email_notifications ?? true,
        pipeline_alerts: settings.pipeline_alerts ?? true,
        default_target_state: settings.default_target_state || '',
        default_currency: settings.default_currency || 'INR',
        compact_mode: settings.compact_mode ?? false,
        data_retention_opt_in: settings.data_retention_opt_in ?? true,
      })
    }
  }, [settings])

  const handleSave = async (e) => {
    e.preventDefault()
    if (saving) return
    setError(null)
    setSaving(true)
    try {
      await updateSettings({
        ...form,
        default_target_state: form.default_target_state || null,
        default_currency: (form.default_currency || 'INR').trim().toUpperCase(),
      })
      addToast('Preferences saved to your account.', 'success')
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-[#07372F]">Workspace Settings</h2>
        <p className="text-xs text-[#64756D]">
          Customize appearance, regional defaults, notifications, and privacy controls.
        </p>
      </div>

      <form onSubmit={handleSave} className="space-y-6">
        <ErrorBanner message={error} />

        <div className="grid gap-6 lg:grid-cols-2">
          <Card title="Appearance & Layout" subtitle="Synced across your workspace sessions">
            <div className="space-y-4">
              <div>
                <label htmlFor="settings-theme" className="block text-xs font-medium text-[#172923]">
                  Theme Preference
                </label>
                <select
                  id="settings-theme"
                  value={form.theme}
                  onChange={(e) => setForm((p) => ({ ...p, theme: e.target.value }))}
                  className="mt-1 w-full rounded-lg border border-[#cadbd2] bg-white px-3 py-2 text-sm text-[#172923] focus:border-[#087A5B] focus:outline-none focus:ring-2 focus:ring-[#087A5B]/20"
                >
                  <option value="light">Light</option>
                  <option value="dark">Dark</option>
                  <option value="system">System Default</option>
                </select>
              </div>

              <label className="flex items-start gap-3 rounded-lg border border-[#DCE8E1] p-3 text-xs cursor-pointer">
                <input
                  type="checkbox"
                  checked={form.compact_mode}
                  onChange={(e) => setForm((p) => ({ ...p, compact_mode: e.target.checked }))}
                  className="mt-0.5 size-4 rounded border-[#cadbd2] text-[#087A5B] focus:ring-[#087A5B]"
                />
                <div>
                  <div className="font-semibold text-[#172923]">Compact Density Mode</div>
                  <div className="text-[#64756D]">Show tighter padding in tables and result panels.</div>
                </div>
              </label>
            </div>
          </Card>

          <Card title="Market & Currency Defaults" subtitle="Pre-filled when starting new analyses">
            <div className="space-y-4">
              <div>
                <label htmlFor="settings-state" className="block text-xs font-medium text-[#172923]">
                  Default Target Indian State
                </label>
                <select
                  id="settings-state"
                  value={form.default_target_state}
                  onChange={(e) => setForm((p) => ({ ...p, default_target_state: e.target.value }))}
                  className="mt-1 w-full rounded-lg border border-[#cadbd2] bg-white px-3 py-2 text-sm text-[#172923] focus:border-[#087A5B] focus:outline-none focus:ring-2 focus:ring-[#087A5B]/20"
                >
                  {INDIAN_STATES.map((st) => (
                    <option key={st || 'none'} value={st}>
                      {st || 'Auto-recommend best state'}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label htmlFor="settings-currency" className="block text-xs font-medium text-[#172923]">
                  Default Currency Code (3-letter ISO)
                </label>
                <input
                  id="settings-currency"
                  type="text"
                  maxLength={3}
                  value={form.default_currency}
                  onChange={(e) =>
                    setForm((p) => ({ ...p, default_currency: e.target.value.toUpperCase() }))
                  }
                  className="mt-1 w-full rounded-lg border border-[#cadbd2] bg-white px-3 py-2 text-sm uppercase text-[#172923] focus:border-[#087A5B] focus:outline-none focus:ring-2 focus:ring-[#087A5B]/20"
                />
              </div>
            </div>
          </Card>

          <Card title="Notifications & Analysis Alerts" subtitle="Control workspace status notifications">
            <div className="space-y-3">
              <label className="flex items-start gap-3 rounded-lg border border-[#DCE8E1] p-3 text-xs cursor-pointer">
                <input
                  type="checkbox"
                  checked={form.pipeline_alerts}
                  onChange={(e) => setForm((p) => ({ ...p, pipeline_alerts: e.target.checked }))}
                  className="mt-0.5 size-4 rounded border-[#cadbd2] text-[#087A5B] focus:ring-[#087A5B]"
                />
                <div>
                  <div className="font-semibold text-[#172923]">Analysis Completion Alerts</div>
                  <div className="text-[#64756D]">Show completion and review notifications.</div>
                </div>
              </label>

              <label className="flex items-start gap-3 rounded-lg border border-[#DCE8E1] p-3 text-xs cursor-pointer">
                <input
                  type="checkbox"
                  checked={form.email_notifications}
                  onChange={(e) => setForm((p) => ({ ...p, email_notifications: e.target.checked }))}
                  className="mt-0.5 size-4 rounded border-[#cadbd2] text-[#087A5B] focus:ring-[#087A5B]"
                />
                <div>
                  <div className="font-semibold text-[#172923]">Email Digests &amp; Security Alerts</div>
                  <div className="text-[#64756D]">Receive playbook readiness summaries when configured.</div>
                </div>
              </label>
            </div>
          </Card>

          <Card title="Privacy & Data Retention" subtitle="Workspace storage controls">
            <label className="flex items-start gap-3 rounded-lg border border-[#DCE8E1] p-3 text-xs cursor-pointer">
              <input
                type="checkbox"
                checked={form.data_retention_opt_in}
                onChange={(e) => setForm((p) => ({ ...p, data_retention_opt_in: e.target.checked }))}
                className="mt-0.5 size-4 rounded border-[#cadbd2] text-[#087A5B] focus:ring-[#087A5B]"
              />
              <div>
                <div className="font-semibold text-[#172923]">Retain Copilot &amp; Analysis History</div>
                <div className="text-[#64756D]">
                  Keep product analyses and Copilot conversations persisted across logins.
                </div>
              </div>
            </label>
          </Card>
        </div>

        <div className="flex items-center justify-end gap-3">
          <span className="inline-flex items-center gap-1.5 text-xs text-[#64756D]">
            <SlidersHorizontal className="size-3.5" aria-hidden="true" />
            Stored securely per user account
          </span>
          <button
            type="submit"
            disabled={saving}
            className="inline-flex items-center gap-2 rounded-lg bg-[#087A5B] px-5 py-2.5 text-sm font-semibold text-white hover:bg-[#06634A] disabled:opacity-60"
          >
            <Save className="size-4" aria-hidden="true" />
            {saving ? 'Saving…' : 'Save Settings'}
          </button>
        </div>
      </form>

      {/* Expandable Technical System Diagnostics (relocated from main navigation) */}
      <div className="rounded-xl border border-[#DCE8E1] bg-white">
        <div className="flex flex-wrap items-center justify-between gap-2 px-5 py-3.5">
          <button
            type="button"
            onClick={() => setShowDiagnostics((prev) => !prev)}
            aria-expanded={showDiagnostics}
            className="text-left text-xs font-semibold text-[#07372F] hover:text-[#087A5B]"
          >
            {showDiagnostics ? 'Hide System Diagnostics' : 'Show System Diagnostics (Technical)'}
          </button>
          <button
            type="button"
            onClick={refreshHealth}
            className="rounded-md border border-[#DCE8E1] px-2.5 py-1 text-[11px] font-medium text-[#64756D] hover:bg-[#F5FAF7] hover:text-[#172923]"
          >
            Refresh Status
          </button>
        </div>
        {showDiagnostics && (
          <div className="border-t border-[#DCE8E1] px-5 py-4 flex flex-wrap gap-2 text-xs">
            <span className="rounded-full border border-[#DCE8E1] bg-[#F5FAF7] px-3 py-1 text-[#64756D]">
              API:{' '}
              <strong className="text-[#07372F]">
                {apiHealth === 'ok' ? 'Connected' : apiHealth === 'loading' ? 'Checking' : 'Unavailable'}
              </strong>
            </span>
            {serviceHealth && (
              <>
                <span className="rounded-full border border-[#DCE8E1] bg-[#F5FAF7] px-3 py-1 text-[#64756D]">
                  DB:{' '}
                  <strong className="text-[#07372F]">
                    {typeof serviceHealth.database === 'string'
                      ? serviceHealth.database
                      : serviceHealth.database?.status || 'unknown'}
                  </strong>
                </span>
                <span className="rounded-full border border-[#DCE8E1] bg-[#F5FAF7] px-3 py-1 text-[#64756D]">
                  Redis:{' '}
                  <strong className="text-[#07372F]">
                    {typeof serviceHealth.redis === 'string'
                      ? serviceHealth.redis
                      : serviceHealth.redis?.status || 'unknown'}
                  </strong>
                </span>
                <span className="rounded-full border border-[#DCE8E1] bg-[#F5FAF7] px-3 py-1 text-[#64756D]">
                  Background tasks:{' '}
                  <strong className="text-[#07372F]">
                    {(serviceHealth.celery_registered_tasks || []).length}
                  </strong>
                </span>
              </>
            )}
          </div>
        )}
      </div>
    </div>
  )
}

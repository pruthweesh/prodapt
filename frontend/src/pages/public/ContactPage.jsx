import { useState } from 'react'
import { CheckCircle2, Mail, MessageSquare, Send } from 'lucide-react'
import { extractErrorMessage } from '../../api/client'
import { submitContactInquiry } from '../../api/endpoints'
import { ErrorBanner } from '../../components/common/Card'
import { PublicLayout } from '../../components/layout/PublicLayout'

export function ContactPage() {
  const [form, setForm] = useState({
    name: '',
    email: '',
    company: '',
    topic: 'Workspace & Onboarding',
    message: '',
  })
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState(null)
  const [submittedMessage, setSubmittedMessage] = useState(null)

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (submitting) return
    setError(null)
    setSubmittedMessage(null)

    if (form.name.trim().length < 2) {
      setError('Please enter your full name.')
      return
    }
    if (!form.email.includes('@')) {
      setError('Please enter a valid email address.')
      return
    }
    if (form.message.trim().length < 10) {
      setError('Please include at least 10 characters in your message.')
      return
    }

    setSubmitting(true)
    try {
      const res = await submitContactInquiry({
        name: form.name.trim(),
        email: form.email.trim(),
        company: form.company.trim() || null,
        topic: form.topic,
        message: form.message.trim(),
      })
      setSubmittedMessage(res.message || 'Thank you — your message has been received.')
      setForm({ name: '', email: '', company: '', topic: 'Workspace & Onboarding', message: '' })
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <PublicLayout>
      <div className="mx-auto max-w-3xl px-4 py-14 sm:px-6 lg:px-8">
        <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-[#087A5B]">
          <Mail className="size-4" aria-hidden="true" />
          <span>Support &amp; Inquiries</span>
        </div>
        <h1 className="mt-2 text-3xl font-bold tracking-tight text-[#07372F]">Contact Prodapt</h1>
        <p className="mt-2 text-sm text-[#64756D]">
          Have questions about regional market insights, onboarding, or custom documents? Send us a note.
        </p>

        <div className="mt-8 rounded-xl border border-[#DCE8E1] bg-white p-6 shadow-xs">
          {submittedMessage ? (
            <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-5 text-emerald-900">
              <div className="flex items-center gap-2 text-sm font-semibold">
                <CheckCircle2 className="size-5 text-emerald-600" aria-hidden="true" />
                <span>Message Submitted</span>
              </div>
              <p className="mt-1.5 text-xs">{submittedMessage}</p>
            </div>
          ) : (
            <form onSubmit={handleSubmit} className="space-y-4">
              <ErrorBanner message={error} />
              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label htmlFor="contact-name" className="block text-xs font-medium text-slate-700">
                    Full Name
                  </label>
                  <input
                    id="contact-name"
                    type="text"
                    required
                    value={form.name}
                    onChange={(e) => setForm((p) => ({ ...p, name: e.target.value }))}
                    className="mt-1 w-full rounded-lg border border-[#cadbd2] px-3 py-2 text-sm focus:border-[#087A5B] focus:outline-none focus:ring-2 focus:ring-[#087A5B]/20"
                  />
                </div>
                <div>
                  <label htmlFor="contact-email" className="block text-xs font-medium text-slate-700">
                    Work Email
                  </label>
                  <input
                    id="contact-email"
                    type="email"
                    required
                    value={form.email}
                    onChange={(e) => setForm((p) => ({ ...p, email: e.target.value }))}
                    className="mt-1 w-full rounded-lg border border-[#cadbd2] px-3 py-2 text-sm focus:border-[#087A5B] focus:outline-none focus:ring-2 focus:ring-[#087A5B]/20"
                  />
                </div>
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label htmlFor="contact-company" className="block text-xs font-medium text-slate-700">
                    Company (Optional)
                  </label>
                  <input
                    id="contact-company"
                    type="text"
                    value={form.company}
                    onChange={(e) => setForm((p) => ({ ...p, company: e.target.value }))}
                    className="mt-1 w-full rounded-lg border border-[#cadbd2] px-3 py-2 text-sm focus:border-[#087A5B] focus:outline-none focus:ring-2 focus:ring-[#087A5B]/20"
                  />
                </div>
                <div>
                  <label htmlFor="contact-topic" className="block text-xs font-medium text-slate-700">
                    Topic
                  </label>
                  <select
                    id="contact-topic"
                    value={form.topic}
                    onChange={(e) => setForm((p) => ({ ...p, topic: e.target.value }))}
                    className="mt-1 w-full rounded-lg border border-[#cadbd2] bg-white px-3 py-2 text-sm focus:border-[#087A5B] focus:outline-none focus:ring-2 focus:ring-[#087A5B]/20"
                  >
                    <option value="Workspace & Onboarding">Workspace &amp; Onboarding</option>
                    <option value="Enterprise KB Integration">Enterprise KB Integration</option>
                    <option value="Technical Support">Technical Support</option>
                    <option value="Partnership">Partnership</option>
                  </select>
                </div>
              </div>

              <div>
                <label htmlFor="contact-message" className="block text-xs font-medium text-slate-700">
                  Message
                </label>
                <textarea
                  id="contact-message"
                  rows={4}
                  required
                  value={form.message}
                  onChange={(e) => setForm((p) => ({ ...p, message: e.target.value }))}
                  placeholder="Share details about your product, target states, or support question…"
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
                />
              </div>

              <button
                type="submit"
                disabled={submitting}
                className="inline-flex items-center gap-2 rounded-lg bg-[#087A5B] px-4 py-2.5 text-sm font-semibold text-white hover:bg-[#06634A] disabled:opacity-60"
              >
                <Send className="size-4" aria-hidden="true" />
                {submitting ? 'Sending…' : 'Send Message'}
              </button>
            </form>
          )}
        </div>

        <div className="mt-6 flex items-center gap-2 text-xs text-slate-500">
          <MessageSquare className="size-4 text-slate-400" aria-hidden="true" />
          <span>Authenticated workspace users can also ask product strategy questions anytime in AI Copilot.</span>
        </div>
      </div>
    </PublicLayout>
  )
}

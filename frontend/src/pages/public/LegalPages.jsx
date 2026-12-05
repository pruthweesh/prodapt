import { PublicLayout } from '../../components/layout/PublicLayout'

export function TermsPage() {
  return (
    <PublicLayout>
      <div className="mx-auto max-w-3xl px-4 py-14 sm:px-6 lg:px-8">
        <h1 className="text-3xl font-bold tracking-tight text-[#07372F]">Terms of Service</h1>
        <p className="mt-2 text-xs text-[#64756D]">Last updated: December 2026</p>
        <div className="mt-6 space-y-5 rounded-xl border border-[#DCE8E1] bg-white p-6 text-sm leading-relaxed text-[#172923] shadow-xs">
          <section>
            <h2 className="font-semibold text-slate-900">1. Platform Usage</h2>
            <p className="mt-1">
              Prodapt provides AI-assisted market research, localization recommendations, regulatory flags,
              and draft go-to-market playbooks. Outputs are decision-support insights and require human
              review before legal, financial, or regulatory commitments.
            </p>
          </section>
          <section>
            <h2 className="font-semibold text-slate-900">2. Customer Data Ownership</h2>
            <p className="mt-1">
              You retain ownership of all products, uploaded knowledge documents, pipeline outputs, playbooks,
              and Copilot conversations stored inside your account workspace.
            </p>
          </section>
          <section>
            <h2 className="font-semibold text-slate-900">3. Account Responsibilities</h2>
            <p className="mt-1">
              Keep your password confidential and ensure uploaded knowledge base materials are authorized for
              internal analysis within your organization.
            </p>
          </section>
        </div>
      </div>
    </PublicLayout>
  )
}

export function PrivacyPage() {
  return (
    <PublicLayout>
      <div className="mx-auto max-w-3xl px-4 py-14 sm:px-6 lg:px-8">
        <h1 className="text-3xl font-bold tracking-tight text-[#07372F]">Privacy Policy</h1>
        <p className="mt-2 text-xs text-[#64756D]">Last updated: December 2026</p>
        <div className="mt-6 space-y-5 rounded-xl border border-[#DCE8E1] bg-white p-6 text-sm leading-relaxed text-[#172923] shadow-xs">
          <section>
            <h2 className="font-semibold text-slate-900">1. Account &amp; Session Data</h2>
            <p className="mt-1">
              We store your email, profile metadata, salted scrypt password hashes, and revocable session tokens
              using HttpOnly cookies so authentication credentials are never exposed to client scripts.
            </p>
          </section>
          <section>
            <h2 className="font-semibold text-slate-900">2. Multi-Tenant Isolation</h2>
            <p className="mt-1">
              Every private product, pipeline job, expansion playbook, Copilot thread, and custom knowledge base
              is scoped strictly to your authenticated user ID on the backend.
            </p>
          </section>
          <section>
            <h2 className="font-semibold text-slate-900">3. Preferences &amp; Controls</h2>
            <p className="mt-1">
              You can configure data retention opt-in, notification preferences, and sign out or revoke active
              sessions anytime from your account Settings and Profile pages.
            </p>
          </section>
        </div>
      </div>
    </PublicLayout>
  )
}

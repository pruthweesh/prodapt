import { Link } from 'react-router-dom'
import { ArrowRight, CheckCircle2, Database, Layers, Lock, Zap } from 'lucide-react'
import { PublicLayout } from '../../components/layout/PublicLayout'
import { PIPELINE_AGENTS } from '../../constants/agents'

const PLATFORM_PILLARS = [
  {
    icon: Layers,
    title: '10-Agent Market Analysis Workflow',
    body: 'Evaluates product fit, target regions, culture, distribution, regulations, launch risks, and unit economics in one coordinated run.',
  },
  {
    icon: Database,
    title: 'Private Knowledge Base & Document Upload',
    body: 'Upload regulatory circulars, market reports, or product files (PDF, DOCX, TXT) so recommendations reflect your own verified documents.',
  },
  {
    icon: Zap,
    title: 'Interactive AI Strategy Copilot',
    body: 'Ask follow-up questions about pricing, competitors, packaging, or local entry rules and inspect cited sources side by side.',
  },
  {
    icon: Lock,
    title: 'Private Multi-Tenant Workspaces',
    body: 'Every product, market run, uploaded file, playbook, and Copilot conversation is scoped strictly to your workspace.',
  },
]

export function FeaturesPage() {
  return (
    <PublicLayout>
      <div className="mx-auto max-w-7xl px-4 py-14 sm:px-6 lg:px-8">
        <div className="max-w-3xl">
          <h1 className="text-3xl font-bold tracking-tight text-[#07372F]">
            Platform Features &amp; 10-Agent Capabilities
          </h1>
          <p className="mt-3 text-base text-[#64756D]">
            See how Prodapt combines product profiling, regional mapping, evidence checks,
            and structured playbooks into one workspace.
          </p>
        </div>

        <div className="mt-10 grid gap-6 md:grid-cols-2">
          {PLATFORM_PILLARS.map(({ icon: Icon, title, body }) => (
            <div key={title} className="rounded-xl border border-[#DCE8E1] bg-white p-6 shadow-xs">
              <div className="flex items-center gap-3">
                <div className="flex size-10 items-center justify-center rounded-lg bg-[#E8F5EF] text-[#087A5B]">
                  <Icon className="size-5" aria-hidden="true" />
                </div>
                <h2 className="text-base font-semibold text-[#07372F]">{title}</h2>
              </div>
              <p className="mt-3 text-sm leading-relaxed text-[#64756D]">{body}</p>
            </div>
          ))}
        </div>

        <div className="mt-14">
          <h2 className="text-xl font-bold text-[#07372F]">All 10 Business-Analysis Agents</h2>
          <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {PIPELINE_AGENTS.map((agent, idx) => (
              <div
                key={agent.id}
                className="rounded-xl border border-[#DCE8E1] bg-white p-5 shadow-xs"
              >
                <div className="flex items-center justify-between">
                  <span className="text-xs font-mono font-semibold text-[#087A5B]">
                    AGENT {String(idx + 1).padStart(2, '0')}
                  </span>
                  <CheckCircle2 className="size-4 text-[#00A878]" aria-hidden="true" />
                </div>
                <h3 className="mt-2 text-sm font-semibold text-[#07372F]">{agent.label}</h3>
                <p className="mt-1 text-xs leading-relaxed text-[#64756D]">{agent.description}</p>
              </div>
            ))}
          </div>
        </div>

        <div className="mt-12 flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-[#B7DFCE] bg-[#E8F5EF] px-6 py-8">
          <div>
            <h3 className="text-lg font-bold text-[#07372F]">Ready to analyze your product?</h3>
            <p className="mt-1 text-xs text-[#64756D]">
              Create your account in seconds and run your first expansion analysis.
            </p>
          </div>
          <Link
            to="/signup"
            className="inline-flex items-center gap-2 rounded-lg bg-[#087A5B] px-4 py-2.5 text-xs font-semibold text-white hover:bg-[#06634A]"
          >
            Create Account
            <ArrowRight className="size-4" aria-hidden="true" />
          </Link>
        </div>
      </div>
    </PublicLayout>
  )
}

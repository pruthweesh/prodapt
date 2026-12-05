import { Link } from 'react-router-dom'
import {
  ArrowRight,
  BookOpen,
  Bot,
  CheckCircle2,
  Compass,
  MapPin,
  MessageSquareText,
  ShieldCheck,
} from 'lucide-react'
import { useAuth } from '../../context/AuthContext'
import { PublicLayout } from '../../components/layout/PublicLayout'

const HERO_WORKFLOW = [
  ['01', 'Product Profile & Specs', 'Manual entry or automatic PDF/image extraction'],
  ['02', 'Market Selection', 'Rank top target states with clear evidence'],
  ['03', 'Local Fit & Mapping', 'Cultural fit, regional channels & map pins'],
  ['04', 'Messaging & Compliance', 'Localized packaging, copy & regulatory checks'],
  ['05', 'Risk & Growth Plan', 'Launch risks, pricing & go-to-market economics'],
]

const CAPABILITIES = [
  {
    icon: Bot,
    title: '10 Specialized Analysis Agents',
    desc: 'Evaluate your product, target regions, local culture, logistics, compliance, launch risks, and growth plan in one structured run.',
  },
  {
    icon: MapPin,
    title: 'Interactive Location & Map Insights',
    desc: 'Explore target Indian cities and states on an interactive map with verified coordinates and transparent confidence levels.',
  },
  {
    icon: BookOpen,
    title: '17-Section Expansion Playbook + PDF',
    desc: 'Turn analysis findings into a clear, source-cited expansion playbook ready to review and share as a PDF.',
  },
  {
    icon: MessageSquareText,
    title: 'AI Strategy Copilot',
    desc: 'Ask follow-up questions about pricing, competitors, packaging, or local market fit and see supporting sources.',
  },
]

export function LandingPage() {
  const { isAuthenticated } = useAuth()

  return (
    <PublicLayout>
      {/* Hero */}
      <section className="relative overflow-hidden border-b border-[#DCE8E1] bg-gradient-to-b from-white via-white to-[#F5FAF7]">
        <div className="mx-auto max-w-7xl px-4 py-14 sm:px-6 lg:flex lg:items-center lg:gap-12 lg:px-8 lg:py-20">
          <div className="max-w-2xl">
            <div className="inline-flex items-center gap-2 rounded-full border border-[#B7DFCE] bg-[#E8F5EF] px-3.5 py-1 text-xs font-semibold text-[#064B3C]">
              <Compass className="size-3.5 text-[#087A5B]" aria-hidden="true" />
              <span>AI Product Localization &amp; Market Expansion</span>
            </div>
            <h1 className="mt-5 text-3xl font-bold tracking-tight text-[#07372F] sm:text-5xl leading-[1.12]">
              Launch products into new regional markets with evidence-backed insights.
            </h1>
            <p className="mt-4 text-base leading-relaxed text-[#64756D] sm:text-lg">
              Prodapt brings together 10 domain-analysis agents, your own product documents,
              interactive regional mapping, and an AI Copilot to build clear go-to-market plans.
            </p>
            <div className="mt-8 flex flex-wrap items-center gap-3">
              <Link
                to={isAuthenticated ? '/dashboard' : '/signup'}
                className="inline-flex items-center gap-2 rounded-lg bg-[#087A5B] px-5 py-3 text-sm font-semibold text-white shadow-xs hover:bg-[#06634A] focus:outline-none focus:ring-2 focus:ring-[#087A5B]/40"
              >
                {isAuthenticated ? 'Go to Workspace Dashboard' : 'Create Free Workspace'}
                <ArrowRight className="size-4" aria-hidden="true" />
              </Link>
              <Link
                to={isAuthenticated ? '/copilot' : '/how-it-works'}
                className="inline-flex items-center gap-2 rounded-lg border border-[#DCE8E1] bg-white px-5 py-3 text-sm font-semibold text-[#172923] hover:bg-[#E8F5EF]/60 focus:outline-none focus:ring-2 focus:ring-[#087A5B]/35"
              >
                {isAuthenticated ? 'Open AI Copilot' : 'See How It Works'}
              </Link>
            </div>
            <div className="mt-8 flex flex-wrap gap-5 text-xs text-[#64756D]">
              <span className="inline-flex items-center gap-1.5">
                <CheckCircle2 className="size-4 text-[#087A5B]" aria-hidden="true" />
                Supports Physical, Digital &amp; Concept-stage products
              </span>
              <span className="inline-flex items-center gap-1.5">
                <ShieldCheck className="size-4 text-[#0B8068]" aria-hidden="true" />
                Private workspaces &amp; source-cited recommendations
              </span>
            </div>
          </div>

          {/* Light Mint 10-Agent Workflow Preview */}
          <div className="mt-12 flex-1 lg:mt-0">
            <div className="rounded-2xl border border-[#DCE8E1] bg-[#E8F5EF]/70 p-5 sm:p-6 shadow-sm">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#DCE8E1] pb-3.5">
                <div className="flex items-center gap-2 text-xs font-semibold text-[#064B3C]">
                  <Compass className="size-4 text-[#087A5B]" aria-hidden="true" />
                  <span>10-Agent Market Expansion Flow</span>
                </div>
                <span className="rounded-full border border-[#B7DFCE] bg-white px-2.5 py-0.5 text-[11px] font-semibold text-[#087A5B]">
                  10 Agents Connected
                </span>
              </div>
              <ol className="mt-4 space-y-2.5 text-xs">
                {HERO_WORKFLOW.map(([step, name, desc]) => (
                  <li
                    key={step}
                    className="flex items-center justify-between gap-3 rounded-xl border border-[#DCE8E1] bg-white px-3.5 py-2.5 shadow-2xs"
                  >
                    <div className="min-w-0">
                      <div className="flex items-center gap-2">
                        <span className="inline-flex size-5 shrink-0 items-center justify-center rounded-md bg-[#E8F5EF] font-mono text-[11px] font-bold text-[#087A5B]">
                          {step}
                        </span>
                        <span className="font-semibold text-[#07372F]">{name}</span>
                      </div>
                      <div className="mt-0.5 pl-7 text-[11px] text-[#64756D]">{desc}</div>
                    </div>
                    <span className="shrink-0 rounded-full bg-[#E8F5EF] px-2.5 py-0.5 text-[10px] font-semibold text-[#16834A]">
                      Active
                    </span>
                  </li>
                ))}
              </ol>
            </div>
          </div>
        </div>
      </section>

      {/* Capabilities Grid */}
      <section className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
        <div className="max-w-2xl">
          <h2 className="text-2xl font-bold tracking-tight text-[#07372F]">
            Everything teams need to expand into new regional markets
          </h2>
          <p className="mt-2 text-sm text-[#64756D]">
            Designed for founders, product teams, and launch leads moving from product specs to local execution.
          </p>
        </div>

        <div className="mt-8 grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
          {CAPABILITIES.map(({ icon: Icon, title, desc }) => (
            <div
              key={title}
              className="rounded-xl border border-[#DCE8E1] bg-white p-5 shadow-xs transition-shadow hover:shadow-md"
            >
              <div className="flex size-10 items-center justify-center rounded-lg bg-[#E8F5EF] text-[#087A5B]">
                <Icon className="size-5" aria-hidden="true" />
              </div>
              <h3 className="mt-4 text-sm font-semibold text-[#07372F]">{title}</h3>
              <p className="mt-1.5 text-xs leading-relaxed text-[#64756D]">{desc}</p>
            </div>
          ))}
        </div>

        {/* Clean Light-Mint Callout */}
        <div className="mt-12 flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-[#B7DFCE] bg-[#E8F5EF]/75 px-6 py-7">
          <div>
            <h3 className="text-base font-bold text-[#07372F]">
              Ready to plan your next regional launch?
            </h3>
            <p className="mt-1 text-xs text-[#64756D]">
              Add a product manually or upload a brochure to get your market expansion plan started.
            </p>
          </div>
          <Link
            to={isAuthenticated ? '/expand' : '/signup'}
            className="inline-flex items-center gap-2 rounded-lg bg-[#087A5B] px-4 py-2.5 text-xs font-semibold text-white hover:bg-[#06634A]"
          >
            {isAuthenticated ? 'Open Market Expansion' : 'Start Free Workspace'}
            <ArrowRight className="size-4" aria-hidden="true" />
          </Link>
        </div>
      </section>
    </PublicLayout>
  )
}

import { Link } from 'react-router-dom'
import {
  ArrowRight,
  BookOpen,
  Bot,
  CheckCircle2,
  Compass,
  Globe2,
  Layers,
  MapPin,
  MessageSquareText,
  ShieldCheck,
  Sparkles,
} from 'lucide-react'
import { GlobalMarketAtlas } from '../../components/map/GlobalMarketAtlas'
import { PublicLayout } from '../../components/layout/PublicLayout'
import {
  CinematicReveal,
  HudStaggerGrid,
  HudStaggerItem,
  ScrollParallaxStage,
  SpringInteractive,
} from '../../components/motion/MotionPrimitives'
import { useAuth } from '../../context/AuthContext'
import { useMagneticHover, useSubtleTilt } from '../../hooks/useAnimations'

const HERO_WORKFLOW = [
  ['01', 'Product Profile & Specs', 'Manual entry or automatic PDF/DOCX/XLSX/image extraction'],
  ['02', 'Global Market Discovery', 'Discover & rank promising international or regional markets'],
  ['03', 'Cultural & Geo Fit', 'Local suitability, logistics & coordinate-backed mapping'],
  ['04', 'Messaging & Compliance', 'Localized packaging, copy & regulatory checks'],
  ['05', 'Risk & Growth Plan', 'Launch risks, pricing spreads & go-to-market economics'],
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
    desc: 'Explore 3D global coordinates alongside detailed OpenStreetMap & Leaflet maps with transparent confidence levels.',
  },
  {
    icon: BookOpen,
    title: '17-Section Expansion Playbook + PDF',
    desc: 'Turn analysis findings into a clear, source-cited expansion playbook ready to review and share as a PDF.',
  },
  {
    icon: MessageSquareText,
    title: 'AI Strategy Copilot',
    desc: 'Ask follow-up questions about pricing, competitors, packaging, or local market fit and inspect supporting citations.',
  },
]

function CapabilityCard({ icon: Icon, title, desc }) {
  const tilt = useSubtleTilt(3.5)
  return (
    <HudStaggerItem>
      <div
        style={tilt.style}
        onMouseMove={tilt.onMouseMove}
        onMouseLeave={tilt.onMouseLeave}
        className="hud-panel hud-corners hud-sheen rounded-2xl p-5 card-elevate h-full"
      >
        <div className="flex size-11 items-center justify-center rounded-xl border border-[#B7DFCE]/80 bg-gradient-to-br from-[#E8F5EF] to-[#d2eee2] text-[#087A5B]">
          <Icon className="size-5" aria-hidden="true" />
        </div>
        <h3 className="mt-4 text-sm font-semibold text-[#07372F]">{title}</h3>
        <p className="mt-1.5 text-xs leading-relaxed text-[#64756D]">{desc}</p>
      </div>
    </HudStaggerItem>
  )
}

export function LandingPage() {
  const { isAuthenticated } = useAuth()
  const primaryMag = useMagneticHover(6)
  const secondaryMag = useMagneticHover(4)
  const heroFlowTilt = useSubtleTilt(3.5)

  return (
    <PublicLayout>
      {/* Hero */}
      <section className="relative overflow-hidden border-b border-[#D8E6DF] bg-gradient-to-b from-white/75 via-[#F9FCFA]/68 to-[#F2F8F5]/78 backdrop-blur-[1px] telemetry-grid">
        <div className="mx-auto max-w-7xl px-4 py-14 sm:px-6 lg:flex lg:items-center lg:gap-12 lg:px-8 lg:py-20">
          <CinematicReveal className="max-w-2xl" yOffset={18}>
            <div className="inline-flex items-center gap-2 rounded-full border border-[#B7DFCE] bg-[#E8F5EF]/90 px-3.5 py-1 text-xs font-semibold text-[#064B3C] shadow-2xs backdrop-blur-sm">
              <Sparkles className="size-3.5 text-[#087A5B]" aria-hidden="true" />
              <span>AI Product Localization &amp; Market Expansion</span>
            </div>
            <h1 className="mt-5 text-3xl font-bold tracking-tight text-[#07372F] sm:text-5xl leading-[1.1]">
              Launch products into new regional markets with evidence-backed insights.
            </h1>
            <p className="mt-4 text-base leading-relaxed text-[#5B6E66] sm:text-lg">
              Prodapt brings together 10 domain-analysis agents, your uploaded product files and
              multi-view imagery, interactive global mapping, and an AI Copilot to build traceable go-to-market plans.
            </p>
            <div className="mt-8 flex flex-wrap items-center gap-3">
              <div
                style={primaryMag.style}
                onMouseMove={primaryMag.onMouseMove}
                onMouseLeave={primaryMag.onMouseLeave}
                className="inline-block"
              >
                <SpringInteractive className="inline-block">
                  <Link
                    to={isAuthenticated ? '/dashboard' : '/signup'}
                    className="btn-primary hud-sheen inline-flex items-center gap-2 px-5 py-3 text-sm"
                  >
                    {isAuthenticated ? 'Go to Workspace Dashboard' : 'Create Free Workspace'}
                    <ArrowRight className="size-4" aria-hidden="true" />
                  </Link>
                </SpringInteractive>
              </div>
              <div
                style={secondaryMag.style}
                onMouseMove={secondaryMag.onMouseMove}
                onMouseLeave={secondaryMag.onMouseLeave}
                className="inline-block"
              >
                <SpringInteractive className="inline-block">
                  <Link
                    to={isAuthenticated ? '/copilot' : '/how-it-works'}
                    className="btn-secondary inline-flex items-center gap-2 px-5 py-3 text-sm"
                  >
                    {isAuthenticated ? 'Open AI Copilot' : 'See How It Works'}
                  </Link>
                </SpringInteractive>
              </div>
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
          </CinematicReveal>

          {/* 10-Agent Workflow Preview */}
          <ScrollParallaxStage className="mt-12 flex-1 lg:mt-0">
            <div
              style={heroFlowTilt.style}
              onMouseMove={heroFlowTilt.onMouseMove}
              onMouseLeave={heroFlowTilt.onMouseLeave}
              className="hud-panel hud-corners hud-sheen rounded-2xl p-5 sm:p-6 shadow-lg"
            >
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#D8E6DF] pb-3.5">
                <div>
                  <div className="hud-micro-label mb-1">SYS.PIPELINE // 10-NODE MESH</div>
                  <div className="flex items-center gap-2 text-xs font-semibold text-[#064B3C]">
                    <Compass className="size-4 text-[#087A5B]" aria-hidden="true" />
                    <span>10-Agent Market Expansion Flow</span>
                  </div>
                </div>
                <span className="rounded-full border border-[#B7DFCE] bg-[#E8F5EF] px-2.5 py-0.5 text-[11px] font-semibold text-[#087A5B]">
                  10 Agents Connected
                </span>
              </div>
              <ol className="mt-4 space-y-2.5 text-xs">
                {HERO_WORKFLOW.map(([step, name, desc]) => (
                  <li
                    key={step}
                    className="flex items-center justify-between gap-3 rounded-xl border border-[#D8E6DF] bg-white/85 px-3.5 py-2.5 shadow-2xs backdrop-blur-sm transition hover:border-[#087A5B]/50 hover:translate-x-0.5"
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
          </ScrollParallaxStage>
        </div>
      </section>

      {/* Capabilities Grid */}
      <section className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
        <CinematicReveal className="flex flex-wrap items-end justify-between gap-4">
          <div className="max-w-2xl">
            <div className="inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-[#087A5B]">
              <Layers className="size-3.5" aria-hidden="true" />
              Enterprise Architecture
            </div>
            <h2 className="mt-1.5 text-2xl font-bold tracking-tight text-[#07372F]">
              Everything teams need to expand into new regional markets
            </h2>
            <p className="mt-2 text-sm text-[#64756D]">
              Designed for founders, product teams, and launch leads moving from product specs to verified international execution.
            </p>
          </div>
        </CinematicReveal>

        <HudStaggerGrid className="mt-8 grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
          {CAPABILITIES.map((cap) => (
            <CapabilityCard key={cap.title} {...cap} />
          ))}
        </HudStaggerGrid>

        {/* Interactive Global Market Intelligence Preview */}
        <CinematicReveal delay={0.05} className="mt-12 grid gap-6 lg:grid-cols-12 items-center">
          <div className="min-w-0 lg:col-span-5 space-y-4">
            <span className="inline-flex items-center gap-1.5 rounded-full border border-[#B7DFCE] bg-[#E8F5EF] px-3 py-1 text-xs font-semibold text-[#064B3C]">
              <Globe2 className="size-3.5 text-[#087A5B]" aria-hidden="true" />
              Interactive Global Intelligence
            </span>
            <h3 className="text-xl font-bold text-[#07372F]">
              Two distinct strategies. Worldwide evidence.
            </h3>
            <p className="text-sm leading-relaxed text-[#64756D]">
              Use <strong>Strategy A</strong> to discover promising international markets worldwide, or lock your destination in <strong>Strategy B</strong> to evaluate adaptation tracks, compliance rules, and landed-cost realism without overwriting product specs.
            </p>
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="hud-panel hud-corners rounded-xl p-3.5">
                <div className="text-xs font-bold text-[#07372F]">Strategy A</div>
                <div className="mt-1 text-[11px] text-[#64756D]">Discover &amp; rank highest-potential markets globally</div>
              </div>
              <div className="hud-panel hud-corners rounded-xl p-3.5">
                <div className="text-xs font-bold text-[#07372F]">Strategy B</div>
                <div className="mt-1 text-[11px] text-[#64756D]">Deep localization portfolio for your selected target country</div>
              </div>
            </div>
          </div>
          <div className="min-w-0 lg:col-span-7">
            <GlobalMarketAtlas
              title="Worldwide Expansion Engine Preview"
              subtitle="Rotatable 3D globe (with 2D atlas fallback) ready to plot verified run coordinates."
              emptyMessage="Sign in and run Strategy A or Strategy B to plot verified country coordinates & expansion arcs here."
              heightClass="h-[280px]"
            />
          </div>
        </CinematicReveal>

        {/* Bottom CTA */}
        <CinematicReveal delay={0.08} className="mt-12">
          <div className="hud-panel hud-corners hud-sheen flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-[#B7DFCE] bg-gradient-to-r from-[#E8F5EF]/85 via-white/85 to-[#E8F5EF]/75 px-6 py-7 shadow-xs">
            <div>
              <div className="hud-micro-label mb-1">LAUNCH READINESS // CONSOLE</div>
              <h3 className="text-base font-bold text-[#07372F]">
                Ready to plan your next regional launch?
              </h3>
              <p className="mt-1 text-xs text-[#64756D]">
                Add a product manually or upload a brochure to get your market expansion plan started.
              </p>
            </div>
            <SpringInteractive>
              <Link
                to={isAuthenticated ? '/expand' : '/signup'}
                className="btn-primary hud-sheen inline-flex items-center gap-2 px-5 py-2.5 text-xs"
              >
                {isAuthenticated ? 'Open Market Expansion' : 'Start Free Workspace'}
                <ArrowRight className="size-4" aria-hidden="true" />
              </Link>
            </SpringInteractive>
          </div>
        </CinematicReveal>
      </section>
    </PublicLayout>
  )
}

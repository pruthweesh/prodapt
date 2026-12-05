import { Link } from 'react-router-dom'
import { ArrowRight, BookOpen, Compass, Cpu, PackagePlus } from 'lucide-react'
import { PublicLayout } from '../../components/layout/PublicLayout'

const STEPS = [
  {
    step: 'Step 1',
    icon: PackagePlus,
    title: 'Add Your Product Profile',
    detail:
      'Enter product details manually, upload spec sheets or images for extraction, or combine both and confirm key facts.',
  },
  {
    step: 'Step 2',
    icon: Compass,
    title: 'Choose Discovery or Target Location',
    detail:
      'Let Prodapt suggest top regional markets or pin a mandatory launch state and city directly on the interactive map.',
  },
  {
    step: 'Step 3',
    icon: Cpu,
    title: 'Run 10-Stage Market & Localization Analysis',
    detail:
      'Track live progress across cultural fit, distribution, messaging, visuals, compliance checks, launch risks, and pricing.',
  },
  {
    step: 'Step 4',
    icon: BookOpen,
    title: 'Export Your Playbook & Ask Copilot',
    detail:
      'Review the 17-section Expansion Playbook, export an executive PDF, and follow up on details with AI Copilot.',
  },
]

export function HowItWorksPage() {
  return (
    <PublicLayout>
      <div className="mx-auto max-w-5xl px-4 py-14 sm:px-6 lg:px-8">
        <div className="text-center">
          <span className="inline-flex items-center gap-1.5 rounded-full border border-[#B7DFCE] bg-[#E8F5EF] px-3 py-1 text-xs font-semibold text-[#064B3C]">
            <Compass className="size-3.5 text-[#087A5B]" aria-hidden="true" />
            End-to-End Workflow
          </span>
          <h1 className="mt-4 text-3xl font-bold tracking-tight text-[#07372F]">
            How Prodapt Works
          </h1>
          <p className="mx-auto mt-3 max-w-2xl text-sm leading-relaxed text-[#64756D]">
            Move from product registration to localized packaging guidance, regulatory checks,
            and pricing insights in four clear steps.
          </p>
        </div>

        <div className="mt-12 space-y-5">
          {STEPS.map(({ step, icon: Icon, title, detail }) => (
            <div
              key={step}
              className="flex flex-col gap-4 rounded-xl border border-[#DCE8E1] bg-white p-6 shadow-xs sm:flex-row sm:items-start"
            >
              <div className="flex size-12 shrink-0 items-center justify-center rounded-xl bg-[#E8F5EF] text-[#087A5B]">
                <Icon className="size-6" aria-hidden="true" />
              </div>
              <div>
                <div className="text-xs font-semibold uppercase tracking-wide text-[#087A5B]">
                  {step}
                </div>
                <h2 className="mt-1 text-base font-semibold text-[#07372F]">{title}</h2>
                <p className="mt-1.5 text-sm leading-relaxed text-[#64756D]">{detail}</p>
              </div>
            </div>
          ))}
        </div>

        <div className="mt-10 flex justify-center gap-3">
          <Link
            to="/signup"
            className="inline-flex items-center gap-2 rounded-lg bg-[#087A5B] px-5 py-2.5 text-sm font-semibold text-white hover:bg-[#06634A]"
          >
            Start Free Workspace
            <ArrowRight className="size-4" aria-hidden="true" />
          </Link>
          <Link
            to="/contact"
            className="rounded-lg border border-[#DCE8E1] bg-white px-5 py-2.5 text-sm font-semibold text-[#172923] hover:bg-[#F5FAF7]"
          >
            Contact Team
          </Link>
        </div>
      </div>
    </PublicLayout>
  )
}

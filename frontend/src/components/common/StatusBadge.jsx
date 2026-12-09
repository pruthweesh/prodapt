const VARIANT_STYLES = {
  COMPLETED: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  COMPLETE: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  READY: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  READY_FOR_LOCATION_ANALYSIS: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  HIGH: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  HIGH_COMPATIBILITY: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  SUITABLE: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  COMPLIANT: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  LOW: 'bg-emerald-50 text-emerald-700 border-emerald-200',

  RUNNING: 'bg-[#E8F5EF] text-[#064B3C] border-[#B7DFCE]',
  QUEUED: 'bg-[#E8F5EF] text-[#064B3C] border-[#B7DFCE]',
  PENDING: 'bg-amber-50 text-amber-700 border-amber-200',
  PARTIAL: 'bg-amber-50 text-amber-700 border-amber-200',
  COMPLETE_WITH_LIMITATIONS: 'bg-amber-50 text-amber-800 border-amber-300',
  REVIEW_REQUIRED: 'bg-amber-50 text-amber-800 border-amber-300',
  BLOCKED: 'bg-rose-50 text-rose-700 border-rose-300',
  MEDIUM: 'bg-amber-50 text-amber-700 border-amber-200',
  MODERATE: 'bg-amber-50 text-amber-700 border-amber-200',
  MODERATE_COMPATIBILITY: 'bg-amber-50 text-amber-700 border-amber-200',
  READY_WITH_MISSING_INFORMATION: 'bg-amber-50 text-amber-700 border-amber-200',
  CONDITIONAL_ON_COMPLIANCE: 'bg-amber-50 text-amber-700 border-amber-200',
  NEEDS_CLARIFICATION: 'bg-amber-50 text-amber-700 border-amber-200',

  FAILED: 'bg-rose-50 text-rose-700 border-rose-200',
  NON_COMPLIANT: 'bg-rose-50 text-rose-700 border-rose-200',
  CRITICAL: 'bg-rose-50 text-rose-700 border-rose-200',
  LOW_COMPATIBILITY: 'bg-rose-50 text-rose-700 border-rose-200',

  CANCELLED: 'bg-slate-100 text-slate-600 border-slate-200',
  UNAVAILABLE: 'bg-slate-100 text-slate-600 border-slate-300',
  SKIPPED: 'bg-slate-100 text-slate-600 border-slate-200',
  INSUFFICIENT_EVIDENCE: 'bg-slate-100 text-slate-700 border-slate-300',
  NOT_ENOUGH_INFORMATION: 'bg-slate-100 text-slate-700 border-slate-300',
  INSUFFICIENT: 'bg-slate-100 text-slate-700 border-slate-300',

  // Execution provenance & source quality badges
  LIVE_LLM: 'bg-[#E8F5EF] text-[#064B3C] border-[#B7DFCE]',
  CACHED_LLM: 'bg-cyan-50 text-cyan-800 border-cyan-300',
  LLM_GENERATED: 'bg-[#E8F5EF] text-[#064B3C] border-[#B7DFCE]',
  AI_GROUNDED: 'bg-[#E8F5EF] text-[#064B3C] border-[#B7DFCE]',
  LLM_WITH_DETERMINISTIC_FALLBACK: 'bg-amber-50 text-amber-800 border-amber-300',
  DETERMINISTIC_FALLBACK: 'bg-amber-50 text-amber-800 border-amber-300',
  RULE_BASED: 'bg-sky-50 text-sky-700 border-sky-200',
  UNVERIFIED: 'bg-rose-50 text-rose-700 border-rose-200',
  CURRENT: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  OLD_AUTHORITATIVE: 'bg-amber-50 text-amber-700 border-amber-200',
  POTENTIALLY_OUTDATED: 'bg-rose-50 text-rose-700 border-rose-200',
  UNKNOWN_DATE: 'bg-slate-100 text-slate-600 border-slate-300',
}

const DISPLAY_LABELS = {
  LIVE_LLM: 'LIVE LLM',
  CACHED_LLM: 'CACHED LLM',
  LLM_GENERATED: 'AI-GENERATED',
  LLM_WITH_DETERMINISTIC_FALLBACK: 'AI + FALLBACK',
  DETERMINISTIC_FALLBACK: 'DETERMINISTIC FALLBACK',
  RULE_BASED: 'RULE-BASED',
}

export function StatusBadge({ value, className = '', label = null }) {
  const normalized = String(value || 'UNKNOWN').toUpperCase()
  const style =
    VARIANT_STYLES[normalized] || 'bg-slate-100 text-slate-700 border-slate-200'
  const text = label || DISPLAY_LABELS[normalized] || normalized.replace(/_/g, ' ')

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold tracking-wide ${style} ${className}`}
    >
      {normalized === 'RUNNING' && (
        <span className="size-1.5 rounded-full bg-[#00A878] animate-pulse" />
      )}
      {text}
    </span>
  )
}

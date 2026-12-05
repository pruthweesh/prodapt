import { useEffect, useId, useRef, useState } from 'react'
import { Info, X } from 'lucide-react'

export const METRIC_INFO_COPY = {
  marketOpportunity: {
    title: 'Market Opportunity',
    summary:
      'Summarizes available demand signals, category fit, and regional market indicators retrieved for this location.',
    detail:
      'Derived from verified Knowledge Base documents, distribution characteristics, and category relevance. Unverified markets are labeled without fabricated demand numbers.',
  },
  successConfidence: {
    title: 'Success Confidence',
    summary:
      'Indicates how much reliable evidence supports this recommendation—it is NOT a guarantee of business success.',
    detail:
      'High confidence requires multiple corroborating KB-A and KB-B sources. Insufficient confidence highlights where real-world field verification is still needed.',
  },
  culturalFit: {
    title: 'Cultural Fit',
    summary:
      'Evaluates local taste, language, festive contexts, dietary habits, and consumer sensibilities in the target region.',
    detail:
      'Combines regional cultural intelligence with your product ingredients, packaging language, and brand positioning.',
  },
  competition: {
    title: 'Competition Level',
    summary:
      'Reflects competitor presence and differentiation considerations available in your uploaded or shared market evidence.',
    detail:
      'When local brand pricing or competitor coverage is sparse, Prodapt marks gaps explicitly instead of inventing market shares.',
  },
  evidenceConfidence: {
    title: 'Evidence Confidence',
    summary:
      'Measures source availability, recency, and corroboration backing the claims shown on this screen.',
    detail:
      'Separate from attractiveness: a strong market with thin documentation receives INSUFFICIENT or LOW confidence until sources are added.',
  },
  mandatoryLocation: {
    title: 'Mandatory Target Location',
    summary:
      'Locked target chosen by you. Prodapt preserves this exact market and focuses on how to adapt your product for it.',
    detail:
      'Unlike market discovery, Strategy B never replaces your selected target location with a different state.',
  },
  productModification: {
    title: 'Product Modification',
    summary:
      'Explains why a change in taste, packaging, language, pricing, or compliance is recommended for the target market.',
    detail:
      'Essential changes address clear barriers or rules; optional experiments can be tested selectively without altering core identity.',
  },
  aiDiscoveredLocation: {
    title: 'AI-Discovered Location',
    summary:
      'Additional expansion market identified by evaluating regional category fit and retrieved evidence alongside your preferred list.',
    detail:
      'Suggested markets are labeled separately from your preferred or mandatory picks so you retain full selection control.',
  },
  executionMode: {
    title: 'Agent Execution Mode',
    summary:
      'Shows whether this analysis used AI synthesis, a deterministic fallback when AI providers were unavailable, or transparent rules.',
    detail:
      'Deterministic fallback outputs preserve structured evidence without fabricating AI commentary.',
  },
  sourceQuality: {
    title: 'Source Quality & Authority',
    summary:
      'Separates official government, regulatory, and standards authorities from commercial consultants, blogs, or search-only snippets.',
    detail:
      'Commercial pages and social posts are labeled LOW or UNVERIFIED and cannot independently confirm legal compliance.',
  },
}

export function InfoPopover({
  label,
  title,
  summary,
  detail = null,
  align = 'left',
  className = '',
}) {
  const [open, setOpen] = useState(false)
  const [showDetail, setShowDetail] = useState(false)
  const rootRef = useRef(null)
  const popoverId = useId()

  useEffect(() => {
    if (!open) return undefined
    const handleKey = (e) => {
      if (e.key === 'Escape') {
        setOpen(false)
      }
    }
    const handlePointer = (e) => {
      if (rootRef.current && !rootRef.current.contains(e.target)) {
        setOpen(false)
      }
    }
    document.addEventListener('keydown', handleKey)
    document.addEventListener('mousedown', handlePointer)
    return () => {
      document.removeEventListener('keydown', handleKey)
      document.removeEventListener('mousedown', handlePointer)
    }
  }, [open])

  const alignClass = align === 'right' ? 'right-0' : 'left-0'

  return (
    <span ref={rootRef} className={`relative inline-flex items-center ${className}`}>
      <button
        type="button"
        aria-label={`More info about ${label || title}`}
        aria-expanded={open}
        aria-controls={popoverId}
        onClick={(e) => {
          e.stopPropagation()
          setOpen((prev) => !prev)
        }}
        className="inline-flex size-4 items-center justify-center rounded-full border border-[#DCE8E1] bg-white text-[#64756D] transition-colors hover:border-[#087A5B] hover:text-[#087A5B] focus:outline-none focus:ring-2 focus:ring-[#087A5B]/35"
      >
        <Info className="size-2.5" aria-hidden="true" />
      </button>

      {open && (
        <div
          id={popoverId}
          role="dialog"
          aria-label={title || label}
          className={`absolute top-full z-40 mt-1.5 w-72 max-w-[85vw] rounded-xl border border-[#DCE8E1] bg-white p-3.5 text-left text-xs shadow-lg ${alignClass}`}
        >
          <div className="flex items-start justify-between gap-2">
            <span className="font-semibold text-[#07372F]">{title || label}</span>
            <button
              type="button"
              aria-label="Close info popover"
              onClick={() => setOpen(false)}
              className="rounded p-0.5 text-[#64756D] hover:bg-[#F5FAF7] hover:text-[#172923]"
            >
              <X className="size-3.5" aria-hidden="true" />
            </button>
          </div>
          <p className="mt-1.5 leading-relaxed text-[#172923]">{summary}</p>
          {detail && (
            <div className="mt-2">
              {showDetail ? (
                <p className="rounded-lg bg-[#F5FAF7] p-2 text-[11px] leading-relaxed text-[#64756D]">
                  {detail}
                </p>
              ) : (
                <button
                  type="button"
                  onClick={() => setShowDetail(true)}
                  className="text-[11px] font-semibold text-[#087A5B] hover:underline"
                >
                  Learn how this is calculated
                </button>
              )}
            </div>
          )}
        </div>
      )}
    </span>
  )
}

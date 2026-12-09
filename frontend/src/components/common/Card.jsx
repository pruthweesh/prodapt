import { AlertCircle, Inbox, Loader2 } from 'lucide-react'

export function Card({ title, subtitle, action, icon: Icon = null, hud = false, children, className = '' }) {
  return (
    <section
      className={`min-w-0 rounded-2xl border border-[#D8E6DF] bg-white/90 backdrop-blur-md card-elevate hud-sheen animate-fade-up ${
        hud ? 'hud-panel hud-corners' : ''
      } ${className}`}
    >
      {(title || action) && (
        <header className="flex flex-wrap items-center justify-between gap-3 border-b border-[#D8E6DF]/75 px-5 py-4">
          <div className="flex min-w-0 flex-1 items-start gap-2.5">
            {Icon && (
              <span className="mt-0.5 flex size-7 shrink-0 items-center justify-center rounded-lg bg-[#E8F5EF] text-[#087A5B]">
                <Icon className="size-4" aria-hidden="true" />
              </span>
            )}
            <div className="min-w-0 flex-1">
              {title && (
                <h2 className="break-words text-base font-semibold tracking-tight text-[#07372F]">
                  {title}
                </h2>
              )}
              {subtitle && (
                <p className="mt-0.5 break-words text-xs text-[#64756D]">{subtitle}</p>
              )}
            </div>
          </div>
          {action && <div className="flex shrink-0 flex-wrap items-center gap-2">{action}</div>}
        </header>
      )}
      <div className="min-w-0 p-4 sm:p-5">{children}</div>
    </section>
  )
}

export function EmptyState({ icon: Icon = Inbox, title, description, action }) {
  return (
    <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-slate-300/90 bg-slate-50/70 px-6 py-10 text-center">
      <div className="mb-3 flex size-12 items-center justify-center rounded-2xl bg-[#E8F5EF] text-[#087A5B] shadow-xs">
        <Icon className="size-5" aria-hidden="true" />
      </div>
      <h3 className="text-sm font-semibold text-slate-900">{title}</h3>
      {description && (
        <p className="mt-1.5 max-w-md text-xs leading-relaxed text-slate-500">
          {description}
        </p>
      )}
      {action && <div className="mt-4">{action}</div>}
    </div>
  )
}

export function ErrorBanner({ message, onRetry }) {
  if (!message) return null
  return (
    <div
      role="alert"
      className="flex flex-wrap items-start justify-between gap-3 rounded-xl border border-rose-200 bg-rose-50/95 px-4 py-3 text-sm text-rose-800 shadow-xs animate-fade-in"
    >
      <div className="flex items-start gap-2.5">
        <AlertCircle className="mt-0.5 size-4 shrink-0 text-rose-600" aria-hidden="true" />
        <span>{message}</span>
      </div>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="rounded-lg border border-rose-300 bg-white px-3 py-1 text-xs font-semibold text-rose-700 transition hover:bg-rose-100 focus:outline-none focus:ring-2 focus:ring-rose-500"
        >
          Retry
        </button>
      )}
    </div>
  )
}

export function LoadingState({ label = 'Loading…' }) {
  return (
    <div className="flex items-center justify-center gap-2.5 py-10 text-sm text-[#64756D]">
      <Loader2 className="size-4 animate-spin text-[#087A5B]" aria-hidden="true" />
      <span>{label}</span>
    </div>
  )
}

export function SkeletonCard({ rows = 3 }) {
  return (
    <div className="rounded-2xl border border-[#D8E6DF] bg-white p-5 space-y-3">
      <div className="h-4 w-1/3 rounded-md shimmer-skeleton" />
      <div className="space-y-2 pt-1">
        {Array.from({ length: rows }).map((_, i) => (
          <div
            key={i}
            className="h-3 rounded-md shimmer-skeleton"
            style={{ width: `${Math.max(45, 92 - i * 16)}%` }}
          />
        ))}
      </div>
    </div>
  )
}

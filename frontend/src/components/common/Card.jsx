import { AlertCircle, Inbox, Loader2 } from 'lucide-react'

export function Card({ title, subtitle, action, children, className = '' }) {
  return (
    <section
      className={`min-w-0 rounded-xl border border-[#DCE8E1] bg-white shadow-xs ${className}`}
    >
      {(title || action) && (
        <header className="flex flex-wrap items-center justify-between gap-3 border-b border-[#DCE8E1]/80 px-5 py-4">
          <div className="min-w-0 flex-1">
            {title && (
              <h2 className="break-words text-base font-semibold text-[#07372F]">{title}</h2>
            )}
            {subtitle && (
              <p className="mt-0.5 break-words text-xs text-[#64756D]">{subtitle}</p>
            )}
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
    <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-slate-300 bg-slate-50/70 px-6 py-10 text-center">
      <div className="mb-3 flex size-11 items-center justify-center rounded-full bg-slate-200/70 text-slate-600">
        <Icon className="size-5" aria-hidden="true" />
      </div>
      <h3 className="text-sm font-semibold text-slate-900">{title}</h3>
      {description && (
        <p className="mt-1 max-w-md text-xs leading-relaxed text-slate-500">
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
      className="flex flex-wrap items-start justify-between gap-3 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800"
    >
      <div className="flex items-start gap-2.5">
        <AlertCircle className="mt-0.5 size-4 shrink-0 text-rose-600" aria-hidden="true" />
        <span>{message}</span>
      </div>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="rounded-md border border-rose-300 bg-white px-2.5 py-1 text-xs font-medium text-rose-700 hover:bg-rose-100 focus:outline-none focus:ring-2 focus:ring-rose-500"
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

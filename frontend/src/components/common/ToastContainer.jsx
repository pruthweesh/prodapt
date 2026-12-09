import { CheckCircle2, Info, X, AlertTriangle } from 'lucide-react'
import { useWorkspace } from '../../context/WorkspaceContext'

const TOAST_STYLES = {
  success: {
    container: 'border-emerald-200/90 bg-emerald-50/95 text-emerald-900',
    icon: CheckCircle2,
    iconColor: 'text-emerald-600',
  },
  error: {
    container: 'border-rose-200/90 bg-rose-50/95 text-rose-900',
    icon: AlertTriangle,
    iconColor: 'text-rose-600',
  },
  info: {
    container: 'border-[#B7DFCE] bg-[#E8F5EF]/95 text-[#07372F]',
    icon: Info,
    iconColor: 'text-[#087A5B]',
  },
}

export function ToastContainer() {
  const { toasts, dismissToast } = useWorkspace()
  if (toasts.length === 0) return null

  return (
    <div
      aria-live="polite"
      className="fixed bottom-4 right-4 z-50 flex max-w-sm flex-col gap-2"
    >
      {toasts.map((toast) => {
        const cfg = TOAST_STYLES[toast.type] || TOAST_STYLES.info
        const Icon = cfg.icon
        return (
          <div
            key={toast.id}
            className={`flex items-start gap-2.5 rounded-xl border px-4 py-3 text-sm shadow-lg backdrop-blur-md animate-fade-up ${cfg.container}`}
          >
            <Icon className={`mt-0.5 size-4 shrink-0 ${cfg.iconColor}`} aria-hidden="true" />
            <span className="flex-1">{toast.message}</span>
            <button
              type="button"
              onClick={() => dismissToast(toast.id)}
              aria-label="Dismiss notification"
              className="rounded-md p-0.5 opacity-70 transition hover:opacity-100 focus:outline-none focus:ring-2 focus:ring-[#087A5B]/40"
            >
              <X className="size-3.5" />
            </button>
          </div>
        )
      })}
    </div>
  )
}

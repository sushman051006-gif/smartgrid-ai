import { AlertCircle, Inbox, Loader2 } from 'lucide-react'

export function LoadingState({ message = 'Loading data...' }) {
  return (
    <div className="flex flex-col items-center justify-center rounded-xl border border-slate-800 bg-slate-900/60 p-10 text-slate-300">
      <Loader2 className="mb-3 h-7 w-7 animate-spin text-sky-400" aria-hidden="true" />
      <p className="text-sm">{message}</p>
    </div>
  )
}

export function ErrorState({ message, onRetry }) {
  return (
    <div
      role="alert"
      className="flex flex-col items-start justify-between gap-4 rounded-xl border border-rose-500/40 bg-rose-950/30 p-5 text-rose-200 sm:flex-row sm:items-center"
    >
      <div className="flex items-start gap-3">
        <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-rose-400" aria-hidden="true" />
        <div>
          <p className="text-sm font-semibold">Unable to load data</p>
          <p className="mt-0.5 text-xs text-rose-200/80">{message}</p>
        </div>
      </div>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="rounded-lg border border-rose-400/40 bg-rose-500/20 px-3 py-1.5 text-xs font-medium text-rose-100 hover:bg-rose-500/30"
        >
          Retry
        </button>
      )}
    </div>
  )
}

export function EmptyState({ title, description, action }) {
  return (
    <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-slate-700 bg-slate-900/40 p-10 text-center">
      <Inbox className="mb-3 h-8 w-8 text-slate-500" aria-hidden="true" />
      <p className="text-sm font-semibold text-slate-200">{title}</p>
      <p className="mt-1 max-w-md text-xs text-slate-400">{description}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  )
}

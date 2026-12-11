import { AlertTriangle, CheckCircle2, HelpCircle } from 'lucide-react'

export function StatusBadge({ label }) {
  if (label === 'Suspicious') {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full border border-rose-500/40 bg-rose-500/15 px-2.5 py-0.5 text-xs font-medium text-rose-300">
        <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />
        Suspicious
      </span>
    )
  }
  if (label === 'Not flagged') {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-500/40 bg-emerald-500/15 px-2.5 py-0.5 text-xs font-medium text-emerald-300">
        <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
        Not flagged
      </span>
    )
  }
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full border border-amber-500/40 bg-amber-500/15 px-2.5 py-0.5 text-xs font-medium text-amber-300">
      <HelpCircle className="h-3.5 w-3.5" aria-hidden="true" />
      Unscorable
    </span>
  )
}

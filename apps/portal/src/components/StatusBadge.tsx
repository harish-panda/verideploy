import { AlertTriangle, CheckCircle2, CircleDashed, ShieldX } from 'lucide-react'
import type { ReleaseState } from '../types'

const labels: Record<ReleaseState, string> = {
  approved: 'Approved',
  warning: 'Review warning',
  blocked: 'Blocked',
  evaluating: 'Evaluating',
  evidence_pending: 'Evidence pending',
}

export function StatusBadge({ state }: { state: ReleaseState }) {
  const Icon =
    state === 'approved'
      ? CheckCircle2
      : state === 'blocked'
        ? ShieldX
        : state === 'warning'
          ? AlertTriangle
          : CircleDashed
  return (
    <span className={`status status--${state}`} aria-label={`Release status: ${labels[state]}`}>
      <Icon size={15} aria-hidden="true" />
      {labels[state]}
    </span>
  )
}

import { AlertTriangle, CheckCircle2, CircleDashed, XCircle } from 'lucide-react'
import type { MonitorAlert, ServiceHealth } from '../types'

const HEALTH: Record<ServiceHealth, { label: string; tone: string; Icon: typeof CheckCircle2 }> = {
  healthy: { label: 'Healthy', tone: 'success', Icon: CheckCircle2 },
  degraded: { label: 'Degraded', tone: 'warning', Icon: AlertTriangle },
  down: { label: 'Down', tone: 'danger', Icon: XCircle },
  no_data: { label: 'No data', tone: 'neutral', Icon: CircleDashed },
}

/** Status is never color alone: every badge carries an icon and a word. */
export function HealthBadge({ status }: { status: ServiceHealth }) {
  const { label, tone, Icon } = HEALTH[status]
  return <span className={`pill pill--${tone}`} aria-label={`Service health: ${label}`}><Icon aria-hidden="true" />{label}</span>
}

export function SeverityBadge({ severity }: { severity: MonitorAlert['severity'] }) {
  return severity === 'critical'
    ? <span className="pill pill--danger"><XCircle aria-hidden="true" />Critical</span>
    : <span className="pill pill--warning"><AlertTriangle aria-hidden="true" />Warning</span>
}

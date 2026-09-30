export function short(value: string, length = 12) {
  return value.length > length ? `${value.slice(0, length)}…` : value
}

export function shortDigest(digest: string) {
  const [algorithm, hash] = digest.includes(':') ? digest.split(':') : ['', digest]
  return `${algorithm ? `${algorithm}:` : ''}${hash.slice(0, 12)}`
}

// The API serializes UTC datetimes without an offset; without this, browsers read them as local time.
export function parseApiDate(value: string) {
  return new Date(/(?:Z|[+-]\d{2}:?\d{2})$/.test(value) ? value : `${value}Z`)
}

export function formatDateTime(value: string) {
  const date = parseApiDate(value)
  return Number.isFinite(date.getTime()) ? date.toLocaleString() : '—'
}

const shortDateTime = new Intl.DateTimeFormat(undefined, { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', second: '2-digit' })

/** Compact absolute time for dense tables, for example "26 Sep, 21:00:18". */
export function formatShortDateTime(value: string) {
  return shortDateTime.format(parseApiDate(value))
}

const relativeFormat = new Intl.RelativeTimeFormat('en', { numeric: 'auto' })

export function relativeTime(value: string, now = Date.now()) {
  const time = parseApiDate(value).getTime()
  // A missing or malformed timestamp must never take a whole page down.
  if (!Number.isFinite(time)) return '—'
  const seconds = Math.round((time - now) / 1000)
  const abs = Math.abs(seconds)
  if (abs < 45) return 'just now'
  if (abs < 3600) return relativeFormat.format(Math.round(seconds / 60), 'minute')
  if (abs < 86400) return relativeFormat.format(Math.round(seconds / 3600), 'hour')
  return relativeFormat.format(Math.round(seconds / 86400), 'day')
}

export function initials(name: string) {
  const parts = name.replace(/@.*/, '').split(/[\s._-]+/).filter(Boolean)
  return ((parts[0]?.[0] ?? '?') + (parts[1]?.[0] ?? '')).toUpperCase()
}

export function humanize(value: string) {
  const text = value.replaceAll('_', ' ').replaceAll('.', ' ')
  return text.charAt(0).toUpperCase() + text.slice(1)
}

// Friendly names for audit actions; unknown actions fall back to a humanized code.
const EVENT_LABELS: Record<string, string> = {
  'auth.login': 'Signed in',
  'auth.login_failed': 'Sign-in failed',
  'auth.password_changed': 'Password changed',
  'auth.password_change_failed': 'Password change failed',
  'user.created': 'Member added',
  'organization.created': 'Organization created',
  'tenant.signed_up': 'Organization created',
  'tenant_controls.updated': 'Organization settings changed',
  'project.created': 'Project created',
  'workload.created': 'Service registered',
  'audit.verified': 'Audit trail verified',
  'audit.exported': 'Audit trail exported',
  'release.legal_hold_set': 'Legal hold placed',
  'release.legal_hold_released': 'Legal hold released',
  'retention.applied': 'Retention applied',
  'monitoring.alert_opened': 'Alert opened',
  'monitoring.alert_resolved': 'Alert resolved',
  'monitoring.alert_acknowledged': 'Alert acknowledged',
  'monitoring.target_updated': 'Monitoring settings changed',
  'auth.login_denied': 'Sign-in refused',
  'user.updated': 'Member role changed',
  'user.deactivated': 'Member deactivated',
  'user.reactivated': 'Member reactivated',
  'organization.suspended': 'Organization suspended',
  'organization.reactivated': 'Organization reactivated',
  'team.created': 'Team created',
  'team.member_added': 'Added to team',
  'team.member_updated': 'Team role changed',
  'team.member_removed': 'Removed from team',
  'project.owner_changed': 'Project owner changed',
  'project.change_denied': 'Change refused: not the owning team',
  'release.created': 'Release created',
  'evidence.added': 'Scan result uploaded',
  'evaluation.queued': 'Policy check queued',
  'evaluation.job_succeeded': 'Policy check finished',
  'release.evaluated': 'Policy decision made',
  'deployment.requested': 'Deployment requested',
  'deployment.synced': 'Deployment synced',
  'deployment.verified': 'Deployment verified',
  'rollout.started': 'Rollout started',
  'rollout.analyzed': 'Rollout health checked',
}

export function eventLabel(action: string) {
  return EVENT_LABELS[action] ?? humanize(action)
}

const TARGET_LABELS: Record<string, string> = {
  backgroundjob: 'Job',
  progressiverollout: 'Rollout',
  tenant: 'Organization',
  tenantcontrols: 'Organization limits',
  user: 'Member',
  evidence: 'Scan result',
}

export function targetLabel(targetType: string) {
  return TARGET_LABELS[targetType] ?? humanize(targetType)
}

// Monitoring values (ADR 0026). Units are always written out so no number stands alone.
export const formatMs = (value: number) => (value >= 1000 ? `${(value / 1000).toFixed(value >= 10_000 ? 0 : 1)} s` : `${Math.round(value)} ms`)
export const formatPercent = (value: number, digits = 2) => `${Number(value.toFixed(digits))}%`
export const formatRate = (value: number) => (value >= 1000 ? `${(value / 1000).toFixed(1)}k/min` : `${Number(value.toFixed(value < 10 ? 1 : 0))}/min`)
export const formatMb = (value: number) => (value >= 1024 ? `${(value / 1024).toFixed(1)} GB` : `${Math.round(value)} MB`)

export const ALERT_KIND_LABELS: Record<'availability' | 'latency' | 'error_rate', string> = {
  availability: 'Availability',
  latency: 'Latency',
  error_rate: 'Error rate',
}

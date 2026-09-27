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
  return parseApiDate(value).toLocaleString()
}

const shortDateTime = new Intl.DateTimeFormat(undefined, { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', second: '2-digit' })

/** Compact absolute time for dense tables, for example "26 Sep, 21:00:18". */
export function formatShortDateTime(value: string) {
  return shortDateTime.format(parseApiDate(value))
}

const relativeFormat = new Intl.RelativeTimeFormat('en', { numeric: 'auto' })

export function relativeTime(value: string, now = Date.now()) {
  const seconds = Math.round((parseApiDate(value).getTime() - now) / 1000)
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
  'tenant_controls.updated': 'Organization limits changed',
  'project.created': 'Project created',
  'workload.created': 'Workload registered',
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

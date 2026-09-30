import { useEffect, useState } from 'react'

export type ReleaseFilter = 'all' | 'approved' | 'warning' | 'blocked' | 'pending'
const FILTERS: ReleaseFilter[] = ['all', 'approved', 'warning', 'blocked', 'pending']

export type Route =
  | { page: 'overview' }
  | { page: 'releases'; status: ReleaseFilter; team: string | null; workload: string | null }
  | { page: 'inbox' }
  | { page: 'compare'; a: string | null; b: string | null }
  | { page: 'release'; id: string }
  | { page: 'audit' }
  | { page: 'compliance' }
  | { page: 'services' }
  | { page: 'monitoring'; view: 'services' | 'alerts' }
  | { page: 'service'; id: string }
  | { page: 'teams' }
  | { page: 'team'; id: string }
  | { page: 'runtime' }
  | { page: 'members' }
  | { page: 'organizations' }
  | { page: 'settings' }
  | { page: 'system' }

// Hash routing keeps deep links working behind the static nginx image without server rewrites.
export function parseRoute(hash: string): Route {
  const [path, query = ''] = hash.replace(/^#\/?/, '').split('?')
  const [first, second] = path.split('/').filter(Boolean)
  if (first === 'releases' && second) return { page: 'release', id: decodeURIComponent(second) }
  const params = new URLSearchParams(query)
  if (first === 'releases') {
    const status = params.get('status') as ReleaseFilter | null
    return { page: 'releases', status: status && FILTERS.includes(status) ? status : 'all', team: params.get('team'), workload: params.get('workload') }
  }
  if (first === 'inbox') return { page: 'inbox' }
  if (first === 'compare') return { page: 'compare', a: params.get('a'), b: params.get('b') }
  if (first === 'audit') return { page: 'audit' }
  if (first === 'compliance') return { page: 'compliance' }
  if (first === 'services') return { page: 'services' }
  if (first === 'monitoring' && second) return { page: 'service', id: decodeURIComponent(second) }
  if (first === 'monitoring') return { page: 'monitoring', view: params.get('view') === 'alerts' ? 'alerts' : 'services' }
  if (first === 'teams' && second) return { page: 'team', id: decodeURIComponent(second) }
  if (first === 'teams') return { page: 'teams' }
  if (first === 'runtime') return { page: 'runtime' }
  if (first === 'members') return { page: 'members' }
  if (first === 'organizations') return { page: 'organizations' }
  if (first === 'settings') return { page: 'settings' }
  if (first === 'system') return { page: 'system' }
  return { page: 'overview' }
}

export const href = {
  overview: '#/',
  releases: (status: ReleaseFilter = 'all', scope: { team?: string | null; workload?: string | null } = {}) => {
    const params = new URLSearchParams()
    if (status !== 'all') params.set('status', status)
    if (scope.team) params.set('team', scope.team)
    if (scope.workload) params.set('workload', scope.workload)
    const text = params.toString()
    return text ? `#/releases?${text}` : '#/releases'
  },
  inbox: '#/inbox',
  compare: (a: string, b?: string | null) => `#/compare?a=${encodeURIComponent(a)}${b ? `&b=${encodeURIComponent(b)}` : ''}`,
  release: (id: string) => `#/releases/${encodeURIComponent(id)}`,
  audit: '#/audit',
  compliance: '#/compliance',
  services: '#/services',
  monitoring: (view: 'services' | 'alerts' = 'services') => (view === 'alerts' ? '#/monitoring?view=alerts' : '#/monitoring'),
  service: (workloadId: string) => `#/monitoring/${encodeURIComponent(workloadId)}`,
  teams: '#/teams',
  team: (id: string) => `#/teams/${encodeURIComponent(id)}`,
  runtime: '#/runtime',
  members: '#/members',
  organizations: '#/organizations',
  settings: '#/settings',
  system: '#/system',
}

export function navigate(target: string) {
  if (window.location.hash !== target) window.location.hash = target
}

export function useRoute(): Route {
  const [route, setRoute] = useState(() => parseRoute(window.location.hash))
  useEffect(() => {
    const update = () => {
      setRoute(parseRoute(window.location.hash))
      document.documentElement.scrollTop = 0
    }
    window.addEventListener('hashchange', update)
    return () => window.removeEventListener('hashchange', update)
  }, [])
  return route
}

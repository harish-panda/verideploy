import { useEffect, useState } from 'react'
import type { Release } from './types'

export type ReleaseFilter = 'all' | 'approved' | 'warning' | 'blocked' | 'pending'
const FILTERS: ReleaseFilter[] = ['all', 'approved', 'warning', 'blocked', 'pending']

export type Route =
  | { page: 'overview' }
  | { page: 'releases'; status: ReleaseFilter }
  | { page: 'release'; id: string }
  | { page: 'audit' }
  | { page: 'runtime' }
  | { page: 'members' }
  | { page: 'organizations' }
  | { page: 'settings' }

// Hash routing keeps deep links working behind the static nginx image without server rewrites.
export function parseRoute(hash: string): Route {
  const [path, query = ''] = hash.replace(/^#\/?/, '').split('?')
  const [first, second] = path.split('/').filter(Boolean)
  if (first === 'releases' && second) return { page: 'release', id: decodeURIComponent(second) }
  if (first === 'releases') {
    const status = new URLSearchParams(query).get('status') as ReleaseFilter | null
    return { page: 'releases', status: status && FILTERS.includes(status) ? status : 'all' }
  }
  if (first === 'audit') return { page: 'audit' }
  if (first === 'services' || first === 'runtime') return { page: 'runtime' }
  if (first === 'members') return { page: 'members' }
  if (first === 'organizations') return { page: 'organizations' }
  if (first === 'settings') return { page: 'settings' }
  return { page: 'overview' }
}

export const href = {
  overview: '#/',
  releases: (status: ReleaseFilter = 'all') => (status === 'all' ? '#/releases' : `#/releases?status=${status}`),
  release: (id: string) => `#/releases/${encodeURIComponent(id)}`,
  audit: '#/audit',
  runtime: '#/services',
  members: '#/members',
  organizations: '#/organizations',
  settings: '#/settings',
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

export function matchesFilter(release: Release, filter: ReleaseFilter) {
  if (filter === 'all') return true
  if (filter === 'pending') return release.state === 'evidence_pending' || release.state === 'evaluating'
  return release.state === filter
}

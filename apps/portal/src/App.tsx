import { Building2, ChevronRight, FileClock, LayoutDashboard, Menu, Moon, RefreshCw, Rocket, ServerCog, Settings, Sun, Users, X, XCircle } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import { ApiError, isSessionExpired, listAudit, listReleases, runScenario } from './api'
import { Brand } from './components/Brand'
import { RuntimeWorkloadsPanel } from './components/RuntimeWorkloadsPanel'
import { ScenarioMenu, Toasts, UserMenu } from './components/Shell'
import type { Toast } from './components/Shell'
import { PageHeader } from './components/ui'
import { relativeTime } from './format'
import { AuditLogPage } from './pages/AuditLog'
import { OverviewPage } from './pages/Overview'
import { ReleaseDetailPage } from './pages/ReleaseDetail'
import { ReleasesPage } from './pages/Releases'
import { OrganizationsPage } from './pages/Organizations'
import { MembersPage, SettingsPage } from './pages/Settings'
import { SignIn } from './pages/SignIn'
import { canManageMembers, canManageOrganizations } from './roles'
import { href, navigate, useRoute } from './router'
import type { Route } from './router'
import { SCENARIOS } from './scenarios'
import type { ScenarioKind } from './scenarios'
import type { AuditEvent, PortalRole, Release, TenantContext } from './types'

const STORAGE_KEY = 'verideploy.tenant-context'
const THEME_KEY = 'verideploy.theme'
const WRITER_ROLES: PortalRole[] = ['platform_admin', 'tenant_admin', 'developer']

function loadContext(): TenantContext | null {
  try {
    const value = localStorage.getItem(STORAGE_KEY)
    if (!value) return null
    const stored = JSON.parse(value) as TenantContext
    // A tokenless context predates password sign-in; an expired token would fail every
    // request. Either way, require a fresh sign-in.
    if (!stored.token || isSessionExpired(stored)) {
      localStorage.removeItem(STORAGE_KEY)
      return null
    }
    return stored
  } catch {
    return null
  }
}

function loadTheme(): 'dark' | 'light' {
  const saved = localStorage.getItem(THEME_KEY)
  if (saved === 'dark' || saved === 'light') return saved
  return typeof window.matchMedia === 'function' &&
    window.matchMedia('(prefers-color-scheme: dark)').matches
    ? 'dark'
    : 'light'
}

const PAGE_TITLES: Record<Route['page'], string> = {
  overview: 'Overview',
  releases: 'Releases',
  release: 'Release',
  audit: 'Audit log',
  runtime: 'Services',
  members: 'Members',
  organizations: 'Organizations',
  settings: 'Settings',
}

function App() {
  const route = useRoute()
  const [context, setContext] = useState<TenantContext | null>(loadContext)
  const [releases, setReleases] = useState<Release[] | null>(null)
  const [audit, setAudit] = useState<AuditEvent[] | null>(null)
  const [version, setVersion] = useState(0)
  const [updatedAt, setUpdatedAt] = useState<string | null>(null)
  const [refreshing, setRefreshing] = useState(false)
  const [scenario, setScenario] = useState<ScenarioKind | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [toasts, setToasts] = useState<Toast[]>([])
  const [theme, setTheme] = useState<'dark' | 'light'>(loadTheme)
  const [mobileNav, setMobileNav] = useState(false)

  useEffect(() => {
    document.documentElement.dataset.theme = theme
    localStorage.setItem(THEME_KEY, theme)
    document
      .querySelector<HTMLMetaElement>('meta[name="theme-color"]')
      ?.setAttribute('content', theme === 'dark' ? '#0b0e14' : '#ffffff')
  }, [theme])

  useEffect(() => {
    document.title = context ? `${PAGE_TITLES[route.page]} | VeriDeploy` : 'VeriDeploy | Cloud-Native Release Safety'
  }, [context, route.page])

  // Close the mobile drawer whenever the route changes.
  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setMobileNav(false)
  }, [route])

  const signOut = useCallback((reason?: string) => {
    localStorage.removeItem(STORAGE_KEY)
    setContext(null)
    setReleases(null)
    setAudit(null)
    setNotice(reason ?? null)
    navigate(href.overview)
  }, [])

  const expireSession = useCallback(() => signOut('Your session expired. Sign in again to continue.'), [signOut])

  const refresh = useCallback(async (activeContext: TenantContext) => {
    setRefreshing(true)
    setError(null)
    try {
      const [nextReleases, nextAudit] = await Promise.all([listReleases(activeContext), listAudit(activeContext)])
      setReleases(nextReleases)
      setAudit(nextAudit)
      setUpdatedAt(new Date().toISOString())
      setVersion((value) => value + 1)
    } catch (reason) {
      if (reason instanceof ApiError && reason.status === 401) return expireSession()
      setError(reason instanceof ApiError ? reason.message : 'The portal could not reach VeriDeploy.')
    } finally {
      setRefreshing(false)
    }
  }, [expireSession])

  useEffect(() => {
    // Fetching server state is the intended external synchronization for a new tenant context.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    if (context) void refresh(context)
  }, [context, refresh])

  function pushToast(toast: Omit<Toast, 'id'>) {
    const id = Date.now() + Math.random()
    setToasts((current) => [...current.slice(-2), { ...toast, id }])
    window.setTimeout(() => setToasts((current) => current.filter((item) => item.id !== id)), 6000)
  }

  async function launch(kind: ScenarioKind) {
    if (!context) return
    const label = SCENARIOS.find((item) => item.kind === kind)?.label ?? 'Scenario'
    setScenario(kind)
    setError(null)
    try {
      const detail = await runScenario(context, kind)
      await refresh(context)
      navigate(href.release(detail.id))
      pushToast({ tone: detail.state === 'blocked' ? 'danger' : 'success', title: `${label} finished`, detail: `Decision: ${detail.state.replace('_', ' ')}` })
    } catch (reason) {
      if (reason instanceof ApiError && reason.status === 401) return expireSession()
      setError(reason instanceof ApiError ? reason.message : 'The demonstration could not complete.')
    } finally {
      setScenario(null)
    }
  }

  function saveContext(next: TenantContext) {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(next))
    setNotice(null)
    setContext(next)
    navigate(href.overview)
  }

  if (!context) return <SignIn onComplete={saveContext} theme={theme} setTheme={setTheme} notice={notice} />

  const canRunScenarios = context.role ? WRITER_ROLES.includes(context.role) : false
  // Table pages fit the window and scroll inside their card; other pages scroll normally.
  const fillsWindow = ['releases', 'audit', 'members', 'organizations'].includes(route.page)
  const nav: { pages: Route['page'][]; to: string; label: string; icon: ReactNode; badge?: number }[] = [
    { pages: ['overview'], to: href.overview, label: 'Overview', icon: <LayoutDashboard /> },
    { pages: ['releases', 'release'], to: href.releases(), label: 'Releases', icon: <Rocket />, badge: releases?.length },
    { pages: ['audit'], to: href.audit, label: 'Audit log', icon: <FileClock /> },
    { pages: ['runtime'], to: href.runtime, label: 'Services', icon: <ServerCog /> },
  ]
  const adminNav: typeof nav = [
    ...(canManageMembers(context.role) ? [{ pages: ['members'] as Route['page'][], to: href.members, label: 'Members', icon: <Users /> }] : []),
    ...(canManageOrganizations(context.role) ? [{ pages: ['organizations'] as Route['page'][], to: href.organizations, label: 'Organizations', icon: <Building2 /> }] : []),
    { pages: ['settings'], to: href.settings, label: 'Settings', icon: <Settings /> },
  ]
  const renderNav = (items: typeof nav) => items.map((item) => {
    const active = item.pages.includes(route.page)
    return (
      <a key={item.label} className={`nav-item ${active ? 'nav-item--active' : ''}`} href={item.to} aria-current={active ? 'page' : undefined}>
        {item.icon}<span>{item.label}</span>{item.badge !== undefined && <span className="nav-item__badge">{item.badge}</span>}
      </a>
    )
  })

  return (
    <div className="app-shell">
      <a className="skip-link" href="#main-content">Skip to main content</a>
      {mobileNav && <div className="drawer-backdrop" onClick={() => setMobileNav(false)} aria-hidden="true" />}
      <aside className={`sidebar ${mobileNav ? 'sidebar--open' : ''}`} aria-label="Primary navigation">
        <div className="sidebar__brand">
          <a href={href.overview} className="sidebar__logo"><Brand /></a>
          <button className="icon-button mobile-only" onClick={() => setMobileNav(false)} aria-label="Close navigation"><X /></button>
        </div>
        <div className="tenant-card" title={`Organization ID ${context.id}`}>
          <span className="tenant-card__mark" aria-hidden="true">{context.name.charAt(0).toUpperCase()}</span>
          <span className="tenant-card__text"><strong>{context.name}</strong><small>{context.slug ?? context.id.slice(0, 8)}</small></span>
        </div>
        <nav className="sidebar__nav" aria-label="Sections">
          <p className="nav-label">Workspace</p>
          {renderNav(nav)}
          <p className="nav-label">Admin</p>
          {renderNav(adminNav)}
        </nav>
        <div className="sidebar__foot">
          <UserMenu context={context} theme={theme} setTheme={setTheme} onSignOut={() => signOut()} />
        </div>
      </aside>

      <div className="content-shell">
        <header className="topbar">
          <button className="icon-button mobile-only" onClick={() => setMobileNav(true)} aria-label="Open navigation"><Menu /></button>
          <nav className="breadcrumb" aria-label="Breadcrumb">
            <a href={href.overview} className="hide-sm">{context.name}</a>
            <ChevronRight aria-hidden="true" className="hide-sm" />
            {route.page === 'release' ? (
              <><a href={href.releases()}>Releases</a><ChevronRight aria-hidden="true" /><span aria-current="page" className="mono">{route.id.slice(0, 8)}</span></>
            ) : (
              <span aria-current="page">{PAGE_TITLES[route.page]}</span>
            )}
          </nav>
          <div className="topbar__actions">
            <span className="env-pill hide-sm" title="Releases from this portal deploy to the local staging environment"><span className="env-pill__dot" aria-hidden="true" />Staging</span>
            {!canRunScenarios && <span className="pill pill--neutral hide-sm">View only</span>}
            <span className="updated hide-md" aria-live="polite">{refreshing ? 'Refreshing…' : updatedAt ? `Updated ${relativeTime(updatedAt)}` : ''}</span>
            <button className="icon-button" onClick={() => void refresh(context)} aria-label="Refresh data" disabled={refreshing}><RefreshCw className={refreshing ? 'spin' : ''} /></button>
            <button className="icon-button" onClick={() => setTheme(theme === 'dark' ? 'light' : 'dark')} aria-label={`Use ${theme === 'dark' ? 'light' : 'dark'} theme`}>
              {theme === 'dark' ? <Sun /> : <Moon />}
            </button>
            {canRunScenarios && <ScenarioMenu running={scenario} onRun={(kind) => void launch(kind)} />}
          </div>
        </header>
        <main id="main-content" className={`page ${fillsWindow ? 'page--fill' : ''}`}>
          {error && (
            <div className="inline-alert inline-alert--danger page-alert" role="alert">
              <XCircle aria-hidden="true" />
              <div><strong>Action could not complete</strong><span>{error}</span></div>
              <button className="icon-button icon-button--sm" onClick={() => setError(null)} aria-label="Dismiss error"><X /></button>
            </div>
          )}
          {route.page === 'overview' && <OverviewPage context={context} releases={releases} audit={audit} canRunScenarios={canRunScenarios} />}
          {route.page === 'releases' && <ReleasesPage releases={releases} filter={route.status} />}
          {route.page === 'release' && <ReleaseDetailPage context={context} id={route.id} version={version} onUnauthorized={expireSession} />}
          {route.page === 'audit' && <AuditLogPage audit={audit} />}
          {route.page === 'runtime' && (
            <>
              <PageHeader title="Services" description="Check that the API, the release-advisor AI agent and the MCP server are running, then send the agent a live request." />
              <RuntimeWorkloadsPanel />
            </>
          )}
          {route.page === 'members' && <MembersPage context={context} />}
          {route.page === 'organizations' && (canManageOrganizations(context.role) ? <OrganizationsPage context={context} /> : <PageHeader title="Organizations" description="Only super admins can create and view organizations." />)}
          {route.page === 'settings' && <SettingsPage context={context} />}
        </main>
      </div>
      <Toasts toasts={toasts} dismiss={(id) => setToasts((current) => current.filter((item) => item.id !== id))} />
    </div>
  )
}

export default App

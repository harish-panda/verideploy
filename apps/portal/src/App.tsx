import { Activity, Boxes, Building2, CircleHelp, Gauge, Inbox, ShieldCheck, ChevronRight, FileClock, FlaskConical, LayoutDashboard, Menu, Moon, RefreshCw, Rocket, Settings, Sun, Users, UsersRound, X, XCircle } from 'lucide-react'
import { lazy, Suspense, useCallback, useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { ApiError, getInbox, getReleaseStats, isSessionExpired, listAudit, listReleases, runScenario } from './api'
import { Brand } from './components/Brand'
import { ScenarioMenu, Toasts, UserMenu } from './components/Shell'
import { Tour, TourPrompt } from './components/Tour'
import { MfaEnrollmentGate } from './components/TwoStep'
import type { Toast } from './components/Shell'
import { PageHeader, SkeletonRows } from './components/ui'
import { relativeTime } from './format'
import { AuditLogPage } from './pages/AuditLog'
import { InboxPage } from './pages/Inbox'
import { OverviewPage } from './pages/Overview'
import { ReleaseDetailPage } from './pages/ReleaseDetail'
import { ReleasesPage } from './pages/Releases'
import { ServicesPage } from './pages/Services'
import { TeamDetailPage, TeamsPage } from './pages/Teams'
import { MembersPage, SettingsPage } from './pages/Settings'
import { SignIn } from './pages/SignIn'
import { canManageMembers, canManageOrganizations } from './roles'
import { href, navigate, useRoute } from './router'
import type { Route } from './router'
import { SCENARIOS } from './scenarios'
import { markTourSeen, tourFor, tourSeen } from './tour'
import type { ScenarioKind } from './scenarios'
import type { AuditEvent, PortalRole, ReleaseListItem, ReleaseStats, TenantContext } from './types'

// Pages most people open rarely load on demand, which keeps the first download small.
const ComparePage = lazy(() => import('./pages/Compare').then((module) => ({ default: module.ComparePage })))
const CompliancePage = lazy(() => import('./pages/Compliance').then((module) => ({ default: module.CompliancePage })))
const MonitoringPage = lazy(() => import('./pages/Monitoring').then((module) => ({ default: module.MonitoringPage })))
const ServiceMonitoringPage = lazy(() => import('./pages/Monitoring').then((module) => ({ default: module.ServiceMonitoringPage })))
const OrganizationsPage = lazy(() => import('./pages/Organizations').then((module) => ({ default: module.OrganizationsPage })))
const SystemPage = lazy(() => import('./pages/System').then((module) => ({ default: module.SystemPage })))
const RuntimeLab = lazy(() => import('./pages/RuntimeLab').then((module) => ({ default: module.RuntimeLab })))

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
  inbox: 'Inbox',
  compare: 'Compare releases',
  release: 'Release',
  audit: 'Audit log',
  compliance: 'Compliance',
  services: 'Services',
  monitoring: 'Monitoring',
  service: 'Service monitoring',
  teams: 'Teams',
  team: 'Team',
  runtime: 'Runtime lab',
  members: 'Members',
  organizations: 'Organizations',
  settings: 'Settings',
  system: 'System',
}

function App() {
  const route = useRoute()
  const [context, setContext] = useState<TenantContext | null>(loadContext)
  // Only summaries live here; list pages fetch their own filtered pages from the server.
  const [stats, setStats] = useState<ReleaseStats | null>(null)
  const [releases, setReleases] = useState<ReleaseListItem[] | null>(null)
  const [audit, setAudit] = useState<AuditEvent[] | null>(null)
  const [inboxCount, setInboxCount] = useState<number | null>(null)
  const [version, setVersion] = useState(0)
  const [updatedAt, setUpdatedAt] = useState<string | null>(null)
  const [refreshing, setRefreshing] = useState(false)
  const [scenario, setScenario] = useState<ScenarioKind | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [toasts, setToasts] = useState<Toast[]>([])
  const [theme, setTheme] = useState<'dark' | 'light'>(loadTheme)
  const [mobileNav, setMobileNav] = useState(false)
  const [touring, setTouring] = useState(false)
  // Offer the walkthrough once per person on their first visit from this browser.
  const [tourPrompt, setTourPrompt] = useState(() => {
    const stored = loadContext()
    return stored ? !tourSeen(stored) : false
  })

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
    setStats(null)
    setReleases(null)
    setAudit(null)
    setInboxCount(null)
    setTouring(false)
    setTourPrompt(false)
    // Toasts describe the previous session's actions, so they must not carry over to the next user.
    setToasts([])
    setNotice(reason ?? null)
    navigate(href.overview)
  }, [])

  const expireSession = useCallback(() => signOut('Your session expired. Sign in again to continue.'), [signOut])

  const refresh = useCallback(async (activeContext: TenantContext) => {
    setRefreshing(true)
    setError(null)
    try {
      const [nextReleases, nextStats, nextAudit, nextInbox] = await Promise.all([
        listReleases(activeContext, { limit: 5 }),
        getReleaseStats(activeContext),
        listAudit(activeContext, { limit: 12 }),
        getInbox(activeContext),
      ])
      setReleases(nextReleases.items)
      setStats(nextStats)
      setAudit(nextAudit.items)
      setInboxCount(nextInbox.length)
      setUpdatedAt(new Date().toISOString())
      setVersion((value) => value + 1)
    } catch (reason) {
      if (reason instanceof ApiError && reason.code === 'mfa_session_required') return signOut(reason.message)
      if (reason instanceof ApiError && reason.status === 401) return expireSession()
      // The organization started requiring two-step sign-in during this session.
      if (reason instanceof ApiError && reason.code === 'mfa_enrollment_required') {
        // Keep the same object when the flag is already set, or this refresh would trigger itself.
        return setContext((current) => (current && !current.mfaEnrollmentRequired ? { ...current, mfaEnrollmentRequired: true } : current))
      }
      setError(reason instanceof ApiError ? reason.message : 'The portal could not reach VeriDeploy.')
    } finally {
      setRefreshing(false)
    }
  }, [expireSession, signOut])

  useEffect(() => {
    // Fetching server state is the intended external synchronization for a new tenant context.
    // Nothing but setup is allowed until two-step sign-in is on, so there is nothing to load yet.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    if (context && !context.mfaEnrollmentRequired) void refresh(context)
  }, [context, refresh])

  // Pages that show the shared release list or audit trail refetch on entry, so changes made on
  // other pages (members, owners, settings) never appear stale.
  const previousPage = useRef(route.page)
  useEffect(() => {
    // Only a change of page refetches; the context effect above already covers sign-in.
    if (previousPage.current === route.page) return
    previousPage.current = route.page
    // eslint-disable-next-line react-hooks/set-state-in-effect
    if (context && ['overview', 'releases', 'audit', 'inbox'].includes(route.page)) void refresh(context)
  }, [context, refresh, route.page])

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

  function saveContext(next: TenantContext, recoveryCodesRemaining: number | null = null) {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(next))
    setNotice(null)
    setTourPrompt(!tourSeen(next))
    setContext(next)
    navigate(href.overview)
    if (recoveryCodesRemaining !== null && recoveryCodesRemaining <= 3) {
      pushToast({ tone: 'danger', title: `${recoveryCodesRemaining} recovery code${recoveryCodesRemaining === 1 ? '' : 's'} left`, detail: 'Ask an admin to reset your two-step sign-in, then set it up again for new codes.' })
    }
  }

  /** A new session for the same person, such as after turning on two-step sign-in. */
  function replaceSession(next: TenantContext) {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(next))
    setContext(next)
  }

  function startTour() {
    if (!context) return
    markTourSeen(context, 'started')
    setTourPrompt(false)
    setMobileNav(false)
    setTouring(true)
  }

  function endTour(completed: boolean) {
    if (context) markTourSeen(context, completed ? 'finished' : 'dismissed')
    setTouring(false)
  }

  if (!context) return <SignIn onComplete={saveContext} theme={theme} setTheme={setTheme} notice={notice} />
  if (context.mfaEnrollmentRequired) {
    return (
      <MfaEnrollmentGate
        context={context}
        // The password-only session stops working once the second step is on, so swap it at once
        // and keep showing setup until the recovery codes are saved.
        onEnabled={(next) => replaceSession({ ...next, mfaEnrollmentRequired: true })}
        onEnrolled={() => saveContext({ ...context, mfaEnrollmentRequired: false })}
        onSignOut={() => signOut()}
      />
    )
  }

  const canRunScenarios = context.role ? WRITER_ROLES.includes(context.role) : false
  // Table pages fit the window and scroll inside their card; other pages scroll normally.
  const fillsWindow = ['releases', 'services', 'teams', 'audit', 'members', 'organizations'].includes(route.page)
  const nav: { pages: Route['page'][]; to: string; label: string; icon: ReactNode; badge?: number }[] = [
    { pages: ['overview'], to: href.overview, label: 'Overview', icon: <LayoutDashboard /> },
    { pages: ['inbox'], to: href.inbox, label: 'Inbox', icon: <Inbox />, badge: inboxCount || undefined },
    { pages: ['releases', 'release', 'compare'], to: href.releases(), label: 'Releases', icon: <Rocket />, badge: stats?.all },
    { pages: ['services'], to: href.services, label: 'Services', icon: <Boxes /> },
    { pages: ['monitoring', 'service'], to: href.monitoring(), label: 'Monitoring', icon: <Activity /> },
    { pages: ['teams', 'team'], to: href.teams, label: 'Teams', icon: <UsersRound /> },
    { pages: ['audit'], to: href.audit, label: 'Audit log', icon: <FileClock /> },
    { pages: ['compliance'], to: href.compliance, label: 'Compliance', icon: <ShieldCheck /> },
    { pages: ['runtime'], to: href.runtime, label: 'Runtime lab', icon: <FlaskConical /> },
  ]
  const adminNav: typeof nav = [
    ...(canManageMembers(context.role) ? [{ pages: ['members'] as Route['page'][], to: href.members, label: 'Members', icon: <Users /> }] : []),
    ...(canManageOrganizations(context.role) ? [{ pages: ['organizations'] as Route['page'][], to: href.organizations, label: 'Organizations', icon: <Building2 /> }] : []),
    ...(canManageOrganizations(context.role) ? [{ pages: ['system'] as Route['page'][], to: href.system, label: 'System', icon: <Gauge /> }] : []),
    { pages: ['settings'], to: href.settings, label: 'Settings', icon: <Settings /> },
  ]
  const renderNav = (items: typeof nav) => items.map((item) => {
    const active = item.pages.includes(route.page)
    return (
      <a key={item.label} className={`nav-item ${active ? 'nav-item--active' : ''}`} href={item.to} data-tour={`nav-${item.pages[0]}`} aria-current={active ? 'page' : undefined}>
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
        <div className="tenant-card" data-tour="organization" title={`Organization ID ${context.id}`}>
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
          <UserMenu context={context} theme={theme} setTheme={setTheme} onSignOut={() => signOut()} onTour={startTour} />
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
            ) : route.page === 'service' ? (
              <><a href={href.monitoring()}>Monitoring</a><ChevronRight aria-hidden="true" /><span aria-current="page" className="mono">{route.id.slice(0, 8)}</span></>
            ) : route.page === 'team' ? (
              <><a href={href.teams}>Teams</a><ChevronRight aria-hidden="true" /><span aria-current="page" className="mono">{route.id.slice(0, 8)}</span></>
            ) : (
              <span aria-current="page">{PAGE_TITLES[route.page]}</span>
            )}
          </nav>
          <div className="topbar__actions">
            <span className="env-pill hide-sm" title="Releases from this portal deploy to the local staging environment"><span className="env-pill__dot" aria-hidden="true" />Staging</span>
            {context.role === 'viewer' && <span className="pill pill--neutral hide-sm">View only</span>}
            <span className="updated hide-md" aria-live="polite">{refreshing ? 'Refreshing…' : updatedAt ? `Updated ${relativeTime(updatedAt)}` : ''}</span>
            <button className="icon-button" onClick={() => void refresh(context)} aria-label="Refresh data" disabled={refreshing}><RefreshCw className={refreshing ? 'spin' : ''} /></button>
            <button className="icon-button" data-tour="help" onClick={startTour} aria-label="Take the tour" title="Take the tour"><CircleHelp /></button>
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
          <Suspense fallback={<div className="card"><div className="card__body"><SkeletonRows rows={5} label="Loading page" /></div></div>}>
          {route.page === 'overview' && <OverviewPage context={context} stats={stats} releases={releases} audit={audit} inboxCount={inboxCount} canRunScenarios={canRunScenarios} />}
          {route.page === 'releases' && <ReleasesPage context={context} filter={route.status} team={route.team} workload={route.workload} version={version} onUnauthorized={expireSession} />}
          {route.page === 'inbox' && <InboxPage context={context} version={version} onChange={() => void refresh(context)} onUnauthorized={expireSession} />}
          {route.page === 'compare' && <ComparePage context={context} a={route.a} b={route.b} onUnauthorized={expireSession} />}
          {route.page === 'release' && <ReleaseDetailPage context={context} id={route.id} version={version} onUnauthorized={expireSession} />}
          {route.page === 'services' && <ServicesPage context={context} onUnauthorized={expireSession} />}
          {route.page === 'monitoring' && <MonitoringPage context={context} view={route.view} onUnauthorized={expireSession} />}
          {route.page === 'service' && <ServiceMonitoringPage key={route.id} context={context} id={route.id} onUnauthorized={expireSession} />}
          {route.page === 'teams' && <TeamsPage context={context} onUnauthorized={expireSession} />}
          {route.page === 'team' && <TeamDetailPage context={context} id={route.id} onUnauthorized={expireSession} />}
          {route.page === 'compliance' && <CompliancePage context={context} onUnauthorized={expireSession} />}
          {route.page === 'audit' && <AuditLogPage context={context} version={version} onUnauthorized={expireSession} />}
          {route.page === 'runtime' && <RuntimeLab context={context} />}
          {route.page === 'members' && <MembersPage context={context} />}
          {route.page === 'organizations' && (canManageOrganizations(context.role) ? <OrganizationsPage context={context} /> : <PageHeader title="Organizations" description="Only super admins can create and view organizations." />)}
          {route.page === 'settings' && <SettingsPage context={context} onSessionChange={replaceSession} />}
          {route.page === 'system' && (canManageOrganizations(context.role) ? <SystemPage context={context} onUnauthorized={expireSession} /> : <PageHeader title="System" description="Only super admins can see platform operations." />)}
          </Suspense>
        </main>
      </div>
      {touring && <Tour steps={tourFor(context)} onClose={endTour} />}
      {tourPrompt && !touring && (
        <TourPrompt
          name={context.displayName ?? context.actor}
          onStart={startTour}
          onDismiss={() => { markTourSeen(context, 'dismissed'); setTourPrompt(false) }}
        />
      )}
      <Toasts toasts={toasts} dismiss={(id) => setToasts((current) => current.filter((item) => item.id !== id))} />
    </div>
  )
}

export default App

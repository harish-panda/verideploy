import {
  Activity,
  ArrowRight,
  Bot,
  BookOpenCheck,
  Boxes,
  ChevronRight,
  CircleUserRound,
  FileClock,
  Fingerprint,
  LayoutDashboard,
  ListChecks,
  LoaderCircle,
  Menu,
  Moon,
  RefreshCw,
  Rocket,
  ShieldCheck,
  ShieldX,
  ServerCog,
  Sun,
  X,
} from 'lucide-react'
import { useCallback, useEffect, useMemo, useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import { ApiError, createTenant, getRelease, listAudit, listReleases, runScenario } from './api'
import { DecisionPanel } from './components/DecisionPanel'
import { DeliveryPanel } from './components/DeliveryPanel'
import { EvidenceGrid } from './components/EvidenceGrid'
import { StatusBadge } from './components/StatusBadge'
import { RuntimeWorkloadsPanel } from './components/RuntimeWorkloadsPanel'
import { WorkloadProfilePanel } from './components/WorkloadProfilePanel'
import type { AuditEvent, Release, ReleaseDetail, TenantContext } from './types'

const STORAGE_KEY = 'verideploy.tenant-context'
const THEME_KEY = 'verideploy.theme'
const DEFAULT_TENANT_SLUG = `harish-demo-${Date.now().toString(36)}`

function loadContext(): TenantContext | null {
  try {
    const value = localStorage.getItem(STORAGE_KEY)
    return value ? (JSON.parse(value) as TenantContext) : null
  } catch {
    return null
  }
}

function short(value: string, length = 12) {
  return value.length > length ? `${value.slice(0, length)}…` : value
}

function loadTheme(): 'dark' | 'light' {
  const saved = localStorage.getItem(THEME_KEY)
  if (saved === 'dark' || saved === 'light') return saved
  return typeof window.matchMedia === 'function' &&
    window.matchMedia('(prefers-color-scheme: light)').matches
    ? 'light'
    : 'dark'
}

function App() {
  const [context, setContext] = useState<TenantContext | null>(loadContext)
  const [releases, setReleases] = useState<Release[]>([])
  const [selected, setSelected] = useState<ReleaseDetail | null>(null)
  const [audit, setAudit] = useState<AuditEvent[]>([])
  const [loading, setLoading] = useState(false)
  const [scenario, setScenario] = useState<'safe' | 'blocked' | 'unhealthy' | 'agent' | 'mcp' | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [theme, setTheme] = useState<'dark' | 'light'>(loadTheme)
  const [mobileNav, setMobileNav] = useState(false)

  useEffect(() => {
    document.documentElement.dataset.theme = theme
    localStorage.setItem(THEME_KEY, theme)
    document
      .querySelector<HTMLMetaElement>('meta[name="theme-color"]')
      ?.setAttribute('content', theme === 'dark' ? '#08111f' : '#f4f8fb')
  }, [theme])

  useEffect(() => {
    const state = selected?.state.replaceAll('_', ' ')
    document.title = state
      ? `VeriDeploy | ${state.charAt(0).toUpperCase()}${state.slice(1)} release`
      : 'VeriDeploy | Cloud-Native Release Safety'
  }, [selected?.state])

  const refresh = useCallback(async (activeContext: TenantContext, releaseId?: string) => {
    setLoading(true)
    setError(null)
    try {
      const [nextReleases, nextAudit] = await Promise.all([
        listReleases(activeContext),
        listAudit(activeContext),
      ])
      setReleases(nextReleases)
      setAudit(nextAudit)
      const id = releaseId ?? nextReleases[0]?.id
      setSelected(id ? await getRelease(activeContext, id) : null)
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'The portal could not reach VeriDeploy.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    // Fetching server state is the intended external synchronization for a new tenant context.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    if (context) void refresh(context)
  }, [context, refresh])

  const counts = useMemo(
    () => ({
      approved: releases.filter((release) => release.state === 'approved').length,
      blocked: releases.filter((release) => release.state === 'blocked').length,
      review: releases.filter((release) => release.state === 'warning').length,
      pending: releases.filter((release) => ['evidence_pending', 'evaluating'].includes(release.state)).length,
    }),
    [releases],
  )

  async function launch(kind: 'safe' | 'blocked' | 'unhealthy' | 'agent' | 'mcp') {
    if (!context) return
    setScenario(kind)
    setError(null)
    try {
      const detail = await runScenario(context, kind)
      await refresh(context, detail.id)
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'The demonstration could not complete.')
    } finally {
      setScenario(null)
    }
  }

  async function selectRelease(id: string) {
    if (!context) return
    setLoading(true)
    setError(null)
    try {
      setSelected(await getRelease(context, id))
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'Release details are unavailable.')
    } finally {
      setLoading(false)
    }
  }

  function saveContext(next: TenantContext) {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(next))
    setContext(next)
  }

  if (!context) return <Onboarding onComplete={saveContext} theme={theme} setTheme={setTheme} />

  const currentDecision = selected?.decisions.at(-1)
  return (
    <div className="app-shell">
      <a className="skip-link" href="#main-content">Skip to main content</a>
      <aside className={`sidebar ${mobileNav ? 'sidebar--open' : ''}`} aria-label="Primary navigation">
        <div className="brand">
          <img className="brand-mark" src="/verideploy-logo.png" alt="VeriDeploy" />
          <button className="icon-button mobile-close" onClick={() => setMobileNav(false)} aria-label="Close navigation"><X /></button>
        </div>
        <p className="nav-section-label">Release safety</p>
        <nav>
          <a className="nav-item nav-item--active" href="#overview"><LayoutDashboard /> Overview</a>
          <a className="nav-item" href="#releases"><Rocket /> Releases <span>{releases.length}</span></a>
          <a className="nav-item" href="#evidence"><ListChecks /> Evidence</a>
          <a className="nav-item" href="#audit"><FileClock /> Audit trail</a>
        </nav>
        <div className="sidebar-foot">
          <div className="trust-card"><ShieldCheck /><div><strong>Fail-closed policy</strong><span>Mandatory evidence enforced</span></div></div>
          <button className="context-button" onClick={() => { localStorage.removeItem(STORAGE_KEY); setContext(null) }}>
            <CircleUserRound /><span><strong>{context.name}</strong><small>{context.actor}</small></span><ChevronRight />
          </button>
        </div>
      </aside>
      <div className="content-shell">
        <header className="topbar">
          <button className="icon-button menu-button" onClick={() => setMobileNav(true)} aria-label="Open navigation"><Menu /></button>
          <div className="breadcrumb"><span>{context.name}</span><ChevronRight /><span>Release safety</span><ChevronRight /><strong>{selected ? `#${short(selected.id, 8)}` : 'Overview'}</strong></div>
          <div className="top-actions">
            <span className="connection"><i /> API connected</span>
            <button className="icon-button" onClick={() => setTheme(theme === 'dark' ? 'light' : 'dark')} aria-label={`Use ${theme === 'dark' ? 'light' : 'dark'} theme`}>
              {theme === 'dark' ? <Sun /> : <Moon />}
            </button>
            <button className="icon-button" onClick={() => void refresh(context, selected?.id)} aria-label="Refresh dashboard"><RefreshCw /></button>
          </div>
        </header>
        <main id="main-content">
          {error && <div className="error-banner" role="alert"><ShieldCheck /> <div><strong>Action could not complete</strong><span>{error}</span></div><button onClick={() => setError(null)} aria-label="Dismiss error"><X /></button></div>}
          <section className="bento-summary" id="overview">
            <section className="hero bento-card">
              <div><p className="eyebrow">Release command center</p><h1>Ship with evidence, not assumptions.</h1><p>Every decision is bound to an immutable artifact and an explainable security snapshot.</p></div>
              <div className="hero-meta"><span><Fingerprint /> Tenant</span><strong>{short(context.id, 18)}</strong><small>Staging environment</small></div>
            </section>
            <section className="metrics" aria-label="Release summary">
              <Metric label="Approved" value={counts.approved} detail="Ready to promote" icon={<ShieldCheck />} tone="success" />
              <Metric label="Blocked" value={counts.blocked} detail="Requires remediation" icon={<ShieldX />} tone="danger" />
              <Metric label="Warnings" value={counts.review} detail="Needs human review" icon={<Activity />} tone="warning" />
              <Metric label="Pending" value={counts.pending} detail="Collecting evidence" icon={<LoaderCircle />} tone="neutral" />
            </section>
          </section>
          <section className="scenario-panel panel" aria-labelledby="demo-title">
            <div><p className="eyebrow">Presentation lab</p><h2 id="demo-title">Run a complete release-safety scenario</h2><p>Create an immutable release, normalize five supply-chain reports, evaluate policy in a background job, and retain tamper-evident proof.</p></div>
            <div className="scenario-actions">
              <button className="button button--primary" disabled={scenario !== null} onClick={() => void launch('safe')}>
                {scenario === 'safe' ? <LoaderCircle className="spin" /> : <ShieldCheck />} Run safe release
              </button>
              <button className="button button--warning" disabled={scenario !== null} onClick={() => void launch('unhealthy')}>
                {scenario === 'unhealthy' ? <LoaderCircle className="spin" /> : <Activity />} Prove unsafe canary
              </button>
              <button className="button button--danger" disabled={scenario !== null} onClick={() => void launch('blocked')}>
                {scenario === 'blocked' ? <LoaderCircle className="spin" /> : <ShieldCheck />} Prove blocked release
              </button>
              <button className="button button--agent" disabled={scenario !== null} onClick={() => void launch('agent')}>
                {scenario === 'agent' ? <LoaderCircle className="spin" /> : <Bot />} Prove AI agent release
              </button>
              <button className="button button--mcp" disabled={scenario !== null} onClick={() => void launch('mcp')}>
                {scenario === 'mcp' ? <LoaderCircle className="spin" /> : <ServerCog />} Prove MCP server release
              </button>
            </div>
          </section>
          <RuntimeWorkloadsPanel />
          {selected && <ReleaseFlow release={selected} />}
          {selected && <WorkloadProfilePanel workload={selected.workload} />}
          {selected && <DeliveryPanel deployment={selected.deployments.at(0)} rollout={selected.rollouts.at(0)} />}
          <section className="workspace-grid">
            <section className="panel releases-panel" id="releases" aria-labelledby="releases-title">
              <div className="panel-heading"><div><p className="eyebrow">Release queue</p><h2 id="releases-title">Recent candidates</h2></div><span className="record-count">{releases.length} records</span></div>
              {loading && releases.length === 0 ? <LoadingRows /> : releases.length === 0 ? (
                <div className="empty-state"><Boxes /><strong>No releases yet</strong><p>Run one safe and one blocked scenario to create interview-ready proof.</p></div>
              ) : (
                <div className="release-list">
                  {releases.map((release) => (
                    <button key={release.id} className={`release-row ${selected?.id === release.id ? 'release-row--selected' : ''}`} onClick={() => void selectRelease(release.id)}>
                      <span className="release-main"><strong>{short(release.artifact_digest, 22)}</strong><small>Commit {short(release.commit_sha, 9)} · rev {release.evidence_revision}</small></span>
                      <StatusBadge state={release.state} /><ChevronRight aria-hidden="true" />
                    </button>
                  ))}
                </div>
              )}
            </section>
            <section className="panel identity-panel" aria-labelledby="identity-title">
              <p className="eyebrow">Immutable identity</p><h2 id="identity-title">Selected release</h2>
              {selected ? <dl><div><dt>Artifact digest</dt><dd title={selected.artifact_digest}>{short(selected.artifact_digest, 28)}</dd></div><div><dt>Commit</dt><dd>{short(selected.commit_sha, 16)}</dd></div><div><dt>Evidence revision</dt><dd>{selected.evidence_revision}</dd></div><div><dt>Submitted by</dt><dd>{selected.created_by}</dd></div></dl> : <p className="empty-copy">Select or create a release to inspect its immutable identity.</p>}
            </section>
          </section>
          <div className="evidence-stack" id="evidence"><DecisionPanel decision={currentDecision} />{selected && <EvidenceGrid evidence={selected.evidence} />}</div>
          <section className="panel audit-panel" id="audit" aria-labelledby="audit-title">
            <div className="panel-heading"><div><p className="eyebrow">Accountability</p><h2 id="audit-title">Recent audit events</h2></div><BookOpenCheck /></div>
            {audit.length === 0 ? <p className="empty-copy">Material actions will appear here with actor and timestamp.</p> : <ol className="timeline">{audit.slice(0, 10).map((event) => <li key={event.id}><i /><div><strong>{event.action.replaceAll('.', ' ')}</strong><span>{event.actor_id} · {event.target_type}</span></div><time dateTime={event.occurred_at}>{new Date(event.occurred_at).toLocaleString()}</time></li>)}</ol>}
          </section>
        </main>
      </div>
    </div>
  )
}

function Metric({ label, value, detail, icon, tone }: { label: string; value: number; detail: string; icon: ReactNode; tone: string }) {
  return <article className={`metric metric--${tone}`}><span className={`metric-icon metric-icon--${tone}`}>{icon}</span><div><span>{label}</span><strong>{value}</strong><small>{detail}</small></div></article>
}

function ReleaseFlow({ release }: { release: ReleaseDetail }) {
  const decision = release.decisions.at(-1)
  const policyTone = decision
    ? decision.outcome === 'approved'
      ? 'success'
      : decision.outcome === 'warning'
        ? 'warning'
        : 'danger'
    : release.state === 'evaluating'
      ? 'running'
      : 'pending'
  const promotionTone = release.state === 'approved'
    ? 'success'
    : release.state === 'blocked'
      ? 'danger'
      : release.state === 'warning'
        ? 'warning'
        : 'pending'
  const stages = [
    { label: 'Artifact', detail: 'Bound', tone: 'success', icon: <Fingerprint /> },
    {
      label: 'Evidence',
      detail: release.evidence.length ? `${release.evidence.length} signals` : 'Waiting',
      tone: release.evidence.length ? 'success' : 'pending',
      icon: <ListChecks />,
    },
    {
      label: 'Policy',
      detail: decision ? decision.outcome[0].toUpperCase() + decision.outcome.slice(1) : release.state === 'evaluating' ? 'Evaluating' : 'Waiting',
      tone: policyTone,
      icon: decision?.outcome === 'blocked' ? <ShieldX /> : <ShieldCheck />,
    },
    {
      label: 'Promotion',
      detail: release.state === 'approved' ? 'Ready' : release.state === 'blocked' ? 'Stopped' : release.state === 'warning' ? 'Review' : 'Waiting',
      tone: promotionTone,
      icon: <Rocket />,
    },
  ]

  return (
    <section className="release-flow-panel panel" aria-labelledby="release-flow-title">
      <div className="flow-heading">
        <div>
          <p className="eyebrow">Release path</p>
          <h2 id="release-flow-title">Safety pipeline <span>#{short(release.id, 8)}</span></h2>
        </div>
        <StatusBadge state={release.state} />
      </div>
      <ol className="release-flow" aria-label="Release safety stages">
        {stages.map((stage) => (
          <li className={`flow-stage flow-stage--${stage.tone}`} key={stage.label}>
            <span className="flow-stage-icon" aria-hidden="true">{stage.icon}</span>
            <span><strong>{stage.label}</strong><small>{stage.detail}</small></span>
          </li>
        ))}
      </ol>
    </section>
  )
}

function LoadingRows() {
  return <div className="loading-rows" aria-label="Loading releases"><span /><span /><span /></div>
}

function Onboarding({ onComplete, theme, setTheme }: { onComplete: (context: TenantContext) => void; theme: 'dark' | 'light'; setTheme: (theme: 'dark' | 'light') => void }) {
  const [name, setName] = useState('Harish Demo Lab')
  const [slug, setSlug] = useState(DEFAULT_TENANT_SLUG)
  const [tenantId, setTenantId] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function submit(event: FormEvent) {
    event.preventDefault(); setBusy(true); setError(null)
    try {
      if (tenantId.trim()) onComplete({ id: tenantId.trim(), name: name.trim() || 'Demo tenant', actor: 'harish-demo' })
      else onComplete(await createTenant(name.trim(), slug.trim()))
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'Could not create the demonstration tenant.')
    } finally { setBusy(false) }
  }

  return <main className="onboarding"><button className="icon-button theme-float" onClick={() => setTheme(theme === 'dark' ? 'light' : 'dark')} aria-label="Toggle theme">{theme === 'dark' ? <Sun /> : <Moon />}</button><section className="onboarding-copy"><img src="/verideploy-logo.png" alt="VeriDeploy" /><p className="eyebrow">Evidence-driven DevSecOps</p><h1>Know why a release is safe before it reaches production.</h1><p>VeriDeploy binds immutable artifacts to security evidence, applies deterministic policy, and preserves every decision for audit.</p><ul><li><ShieldCheck /> Explainable pass, warning and block outcomes</li><li><Fingerprint /> Tenant-isolated evidence and audit history</li><li><Activity /> Durable background evaluation</li></ul></section><section className="onboarding-card"><p className="eyebrow">Local demonstration</p><h2>Open your control plane</h2><p>Create a fresh tenant or reconnect using an existing tenant ID.</p>{error && <p className="form-error" role="alert">{error}</p>}<form onSubmit={(event) => void submit(event)}><label>Tenant name<input value={name} onChange={(event) => setName(event.target.value)} minLength={2} required /></label><label>Tenant slug<input value={slug} onChange={(event) => setSlug(event.target.value)} pattern="[a-z0-9][a-z0-9-]{1,62}" required /></label><div className="or"><span>or reconnect</span></div><label>Existing tenant ID <span>optional</span><input value={tenantId} onChange={(event) => setTenantId(event.target.value)} placeholder="UUID from a previous session" /></label><button className="button button--primary button--wide" disabled={busy}>{busy ? <LoaderCircle className="spin" /> : <Rocket />} {tenantId ? 'Connect to tenant' : 'Create demo tenant'} <ArrowRight /></button></form><small className="privacy-note">Local mode only. The tenant ID is stored in this browser, never sent to analytics.</small></section></main>
}

export default App

import { Activity, ArrowRight, Boxes, Inbox, FileClock, KeyRound, LoaderCircle, ServerCog, ShieldCheck, ShieldX, UserPlus } from 'lucide-react'
import type { JSX, ReactNode } from 'react'
import { Card, EmptyState, PageHeader, SkeletonRows, Timestamp } from '../components/ui'
import { eventLabel } from '../format'
import { canManageMembers } from '../roles'
import { href } from '../router'
import type { AuditEvent, ReleaseListItem, ReleaseStats, TenantContext } from '../types'
import { ReleaseTable } from './Releases'

export function OverviewPage({ context, stats, releases, audit, inboxCount, canRunScenarios }: { context: TenantContext; stats: ReleaseStats | null; releases: ReleaseListItem[] | null; audit: AuditEvent[] | null; inboxCount: number | null; canRunScenarios: boolean }) {
  const all = releases ?? []
  const count = (key: keyof ReleaseStats) => stats?.[key] ?? 0
  const name = context.displayName ?? context.actor.split('@')[0]

  return (
    <>
      <PageHeader title={`Welcome back, ${name}`} description={`Here's what's happening with releases in ${context.name}. Only approved releases can be deployed.`} />

      <section className="kpi-grid" aria-label="Release summary">
        <Kpi label="Approved" value={stats ? count('approved') : null} detail="Ready to deploy" icon={<ShieldCheck />} tone="success" to={href.releases('approved')} />
        <Kpi label="Blocked" value={stats ? count('blocked') : null} detail="Need fixes" icon={<ShieldX />} tone="danger" to={href.releases('blocked')} />
        <Kpi label="Needs review" value={stats ? count('warning') : null} detail="Waiting on a person" icon={<Activity />} tone="warning" to={href.releases('warning')} />
        <Kpi label="Pending" value={stats ? count('pending') : null} detail="Waiting for scans" icon={<LoaderCircle />} tone="neutral" to={href.releases('pending')} />
      </section>

      <div className="overview-grid">
        <div className="overview-column">
        <Card
          id="recent-releases"
          title="Recent releases"
          description="The latest builds and their result"
          flush
          actions={all.length > 0 ? <a className="button button--ghost button--sm" href={href.releases()}>View all <ArrowRight /></a> : undefined}
        >
          {releases === null ? (
            <div className="card__body"><SkeletonRows rows={4} label="Loading releases" /></div>
          ) : all.length === 0 ? (
            <div className="card__body">
              <EmptyState icon={<Boxes />} title="No releases yet">
                {canRunScenarios
                  ? <>Use <strong>Run demo</strong> in the top bar to create a release, attach five security scans and get an explained decision.</>
                  : 'Releases submitted by developers and CI pipelines will appear here.'}
              </EmptyState>
            </div>
          ) : (
            <ReleaseTable releases={all} caption="Recent releases" compact />
          )}
        </Card>
        <QuickActions context={context} blocked={count('blocked')} waiting={inboxCount ?? 0} />
        </div>

        <Card
          className="activity-card"
          id="recent-activity"
          title="Recent activity"
          description="The latest actions in your organization"
          actions={<a className="button button--ghost button--sm" href={href.audit}>Audit log <ArrowRight /></a>}
        >
          {audit === null ? (
            <SkeletonRows rows={5} label="Loading activity" />
          ) : audit.length === 0 ? (
            <EmptyState icon={<FileClock />} title="No activity yet">Sign-ins, releases and deployments will appear here.</EmptyState>
          ) : (
            <ol className="activity activity-scroll" aria-label="Recent activity">
              {audit.slice(0, 12).map((event) => (
                <li key={event.id} className={event.outcome === 'success' ? '' : 'activity--failure'}>
                  <span className="activity__dot" aria-hidden="true" />
                  <div>
                    <strong>{eventLabel(event.action)}</strong>
                    <small>{event.actor_id}</small>
                  </div>
                  <Timestamp value={event.occurred_at} />
                </li>
              ))}
            </ol>
          )}
        </Card>
      </div>
    </>
  )
}

export function Kpi({ label, value, detail, icon, tone, to }: { label: string; value: number | null; detail: string; icon: ReactNode; tone: string; to?: string }) {
  const body = <>
    <span className="kpi__label"><span className="kpi__icon" aria-hidden="true">{icon}</span>{label}</span>
    <strong className="kpi__value">{value ?? '—'}</strong>
    <small>{detail}</small>
  </>
  // Without a destination the tile is a plain summary, not a link.
  return to ? <a className={`kpi kpi--${tone}`} href={to}>{body}</a> : <div className={`kpi kpi--${tone} kpi--static`}>{body}</div>
}

function QuickActions({ context, blocked, waiting }: { context: TenantContext; blocked: number; waiting: number }) {
  const actions = [
    waiting > 0 && { to: href.inbox, icon: <Inbox />, tone: 'danger', title: `${waiting} item${waiting === 1 ? '' : 's'} waiting on a person`, detail: 'Approvals, rollback decisions and reviews' },
    blocked > 0 && { to: href.releases('blocked'), icon: <ShieldX />, tone: 'danger', title: `Fix ${blocked} blocked release${blocked === 1 ? '' : 's'}`, detail: 'See which checks failed and how to fix them' },
    canManageMembers(context.role) && { to: href.members, icon: <UserPlus />, tone: 'brand', title: 'Add a teammate', detail: 'Give someone their own sign-in and role' },
    { to: href.services, icon: <Boxes />, tone: 'brand', title: 'Browse services', detail: 'Who owns each service and its latest decision' },
    { to: href.runtime, icon: <ServerCog />, tone: 'brand', title: 'Check the runtime lab', detail: 'API, AI agent and MCP server status' },
    { to: href.audit, icon: <FileClock />, tone: 'brand', title: 'Review the audit log', detail: 'Who did what, and when' },
    { to: href.settings, icon: <KeyRound />, tone: 'brand', title: 'Change your password', detail: 'Keep your account secure' },
  ].filter((action): action is { to: string; icon: JSX.Element; tone: string; title: string; detail: string } => Boolean(action)).slice(0, 4)
  return (
    <Card id="quick-actions" title="Quick actions">
      <div className="quick-actions">
        {actions.map((action) => (
          <a key={action.title} className="quick-action" href={action.to}>
            <span className={`quick-action__icon quick-action__icon--${action.tone}`} aria-hidden="true">{action.icon}</span>
            <span className="quick-action__text"><strong>{action.title}</strong><small>{action.detail}</small></span>
            <ArrowRight className="quick-action__arrow" aria-hidden="true" />
          </a>
        ))}
      </div>
    </Card>
  )
}

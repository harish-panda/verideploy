import { ArrowLeft, Fingerprint, ListChecks, Rocket, SearchX, ShieldCheck, ShieldX, XCircle } from 'lucide-react'
import { useEffect, useState } from 'react'
import { ApiError, getRelease } from '../api'
import { DecisionPanel } from '../components/DecisionPanel'
import { DeliveryPanel } from '../components/DeliveryPanel'
import { EvidenceGrid } from '../components/EvidenceGrid'
import { StatusBadge } from '../components/StatusBadge'
import { CopyButton, EmptyState, PageHeader, SkeletonRows, Timestamp } from '../components/ui'
import { WorkloadProfilePanel } from '../components/WorkloadProfilePanel'
import { shortDigest } from '../format'
import { href } from '../router'
import type { ReleaseDetail, TenantContext } from '../types'

type LoadState = { status: 'loading' } | { status: 'error'; message: string; notFound: boolean } | { status: 'ready'; release: ReleaseDetail }

export function ReleaseDetailPage({ context, id, version, onUnauthorized }: { context: TenantContext; id: string; version: number; onUnauthorized: () => void }) {
  const [state, setState] = useState<LoadState>({ status: 'loading' })

  useEffect(() => {
    let active = true
    getRelease(context, id)
      .then((release) => { if (active) setState({ status: 'ready', release }) })
      .catch((reason: unknown) => {
        if (!active) return
        if (reason instanceof ApiError && reason.status === 401) return onUnauthorized()
        setState({
          status: 'error',
          notFound: reason instanceof ApiError && reason.status === 404,
          message: reason instanceof ApiError ? reason.message : 'Release details are unavailable.',
        })
      })
    return () => { active = false }
  }, [context, id, version, onUnauthorized])

  // A different release ID resets to the loading state rather than showing the previous release.
  const current = state.status === 'ready' && state.release.id !== id ? { status: 'loading' as const } : state

  if (current.status === 'loading') {
    return <><PageHeader title="Release" description="Loading release details…" /><div className="card"><div className="card__body"><SkeletonRows rows={6} label="Loading release" /></div></div></>
  }
  if (current.status === 'error') {
    return (
      <div className="card"><div className="card__body">
        <EmptyState icon={current.notFound ? <SearchX /> : <XCircle />} title={current.notFound ? 'Release not found' : 'Release could not be loaded'} action={<a className="button button--secondary" href={href.releases()}><ArrowLeft /> Back to releases</a>}>
          {current.notFound ? 'It may belong to another organization, or the link may be wrong.' : current.message}
        </EmptyState>
      </div></div>
    )
  }

  const release = current.release
  const decision = release.decisions.at(-1)
  const deployment = release.deployments.at(0)
  return (
    <>
      <PageHeader
        title={<span className="mono-title">{shortDigest(release.artifact_digest)}</span>}
        description={<>Release of <strong>{release.workload.name}</strong> · commit <code className="code-chip">{release.commit_sha.slice(0, 7)}</code></>}
        meta={<><StatusBadge state={release.state} /><span className="meta-item">Scan revision {release.evidence_revision}</span><span className="meta-item">Submitted by {release.created_by}</span><span className="meta-item"><Timestamp value={release.created_at} /></span></>}
        actions={<a className="button button--secondary" href={href.releases()}><ArrowLeft /> All releases</a>}
      />
      <ReleaseFlow release={release} />
      <div className="detail-grid">
        <div className="detail-grid__main">
          <DecisionPanel decision={decision} />
          <EvidenceGrid evidence={release.evidence} />
        </div>
        <aside className="detail-grid__side" aria-label="Release metadata">
          <section className="card" aria-labelledby="identity-title">
            <div className="card__header"><div><h2 id="identity-title">Details</h2><p>What was checked and who submitted it</p></div></div>
            <div className="card__body">
              <dl className="detail-list">
                <div><dt>Image digest</dt><dd className="with-action"><code title={release.artifact_digest}>{release.artifact_digest.slice(0, 26)}…</code><CopyButton value={release.artifact_digest} label="image digest" /></dd></div>
                <div><dt>Commit</dt><dd className="with-action"><code>{release.commit_sha.slice(0, 16)}</code><CopyButton value={release.commit_sha} label="commit" /></dd></div>
                <div><dt>Scan revision</dt><dd>{release.evidence_revision}</dd></div>
                <div><dt>Submitted by</dt><dd>{release.created_by}</dd></div>
                <div><dt>Release ID</dt><dd className="with-action"><code>{release.id.slice(0, 8)}</code><CopyButton value={release.id} label="release ID" /></dd></div>
              </dl>
            </div>
          </section>
          <WorkloadProfilePanel workload={release.workload} />
          <DeliveryPanel deployment={deployment} rollout={release.rollouts.at(0)} />
        </aside>
      </div>
    </>
  )
}

function ReleaseFlow({ release }: { release: ReleaseDetail }) {
  const decision = release.decisions.at(-1)
  const policyTone = decision
    ? decision.outcome === 'approved' ? 'success' : decision.outcome === 'warning' ? 'warning' : 'danger'
    : release.state === 'evaluating' ? 'running' : 'pending'
  const promotionTone = release.state === 'approved' ? 'success' : release.state === 'blocked' ? 'danger' : release.state === 'warning' ? 'warning' : 'pending'
  const stages = [
    { label: 'Build', detail: 'Image locked', tone: 'success', icon: <Fingerprint /> },
    { label: 'Security scans', detail: release.evidence.length ? `${release.evidence.length} results` : 'Waiting', tone: release.evidence.length ? 'success' : 'pending', icon: <ListChecks /> },
    {
      label: 'Policy check',
      detail: decision ? decision.outcome[0].toUpperCase() + decision.outcome.slice(1) : release.state === 'evaluating' ? 'Evaluating' : 'Waiting',
      tone: policyTone,
      icon: decision?.outcome === 'blocked' ? <ShieldX /> : <ShieldCheck />,
    },
    {
      label: 'Deploy',
      detail: release.state === 'approved' ? 'Ready' : release.state === 'blocked' ? 'Stopped' : release.state === 'warning' ? 'Review' : 'Waiting',
      tone: promotionTone,
      icon: <Rocket />,
    },
  ]
  return (
    <ol className="pipeline" aria-label="Release safety stages">
      {stages.map((stage) => (
        <li className={`pipeline__stage pipeline__stage--${stage.tone}`} key={stage.label}>
          <span className="pipeline__icon" aria-hidden="true">{stage.icon}</span>
          <span className="pipeline__text"><strong>{stage.label}</strong><small>{stage.detail}</small></span>
        </li>
      ))}
    </ol>
  )
}

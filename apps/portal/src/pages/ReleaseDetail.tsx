import { Activity, ArrowLeft, Download, Fingerprint, GitCompare, Gavel, ListChecks, LoaderCircle, Play, Rocket, SearchX, ShieldCheck, ShieldX, XCircle } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import { ApiError, downloadEvidenceBundle, getRelease, setLegalHold } from '../api'
import { DecisionPanel } from '../components/DecisionPanel'
import { DeployDialog, RolloutActionButton, RolloutActionDialog, StartRolloutDialog } from '../components/DeliveryActions'
import { DeliveryPanel } from '../components/DeliveryPanel'
import { EvidenceGrid } from '../components/EvidenceGrid'
import { StatusBadge } from '../components/StatusBadge'
import { CopyButton, EmptyState, Modal, PageHeader, SkeletonRows, Timestamp } from '../components/ui'
import { WorkloadProfilePanel } from '../components/WorkloadProfilePanel'
import { shortDigest } from '../format'
import { rolloutChoices } from '../delivery'
import type { RolloutChoice } from '../delivery'
import { canApproveRollouts, canDeploy, canManageMembers } from '../roles'
import { href } from '../router'
import type { ReleaseDetail, TenantContext } from '../types'

type LoadState = { status: 'loading' } | { status: 'error'; message: string; notFound: boolean } | { status: 'ready'; release: ReleaseDetail }

export function ReleaseDetailPage({ context, id, version, onUnauthorized }: { context: TenantContext; id: string; version: number; onUnauthorized: () => void }) {
  const [state, setState] = useState<LoadState>({ status: 'loading' })
  const [holding, setHolding] = useState(false)
  const [notice, setNotice] = useState<{ tone: 'success' | 'danger'; text: string } | null>(null)
  const [downloading, setDownloading] = useState(false)
  const [dialog, setDialog] = useState<null | { kind: 'deploy' } | { kind: 'rollout' } | { kind: 'action'; choice: RolloutChoice }>(null)

  // After a delivery action, show its outcome and the release as the server now has it.
  const finish = useCallback(async (message: string) => {
    setDialog(null)
    setNotice({ tone: 'success', text: message })
    try {
      const release = await getRelease(context, id)
      setState({ status: 'ready', release })
    } catch (reason) {
      if (reason instanceof ApiError && reason.status === 401) return onUnauthorized()
    }
  }, [context, id, onUnauthorized])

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
  const admin = canManageMembers(context.role)

  async function download() {
    setDownloading(true)
    setNotice(null)
    try {
      const name = await downloadEvidenceBundle(context, release.id)
      setNotice({ tone: 'success', text: `Downloaded ${name}. Its bundle_hash identifies exactly this evidence and decision.` })
    } catch (reason) {
      setNotice({ tone: 'danger', text: reason instanceof ApiError ? reason.message : 'The evidence bundle could not be downloaded.' })
    } finally {
      setDownloading(false)
    }
  }
  const deployment = release.deployments.at(0)
  const rollout = release.rollouts.at(0)
  const deployer = canDeploy(context.role)
  const ownRelease = release.created_by === context.actor
  const verified = deployment?.sync_status === 'synced' && deployment.health_status === 'healthy'
  const deliveryActions = !deployment
    ? deployer && release.state === 'approved'
      ? <button type="button" className="button button--primary" onClick={() => setDialog({ kind: 'deploy' })}><Rocket /> Deploy</button>
      : null
    : <>
        {deployer && !rollout && deployment.strategy !== 'rolling' && (
          verified
            ? <button type="button" className="button button--primary" onClick={() => setDialog({ kind: 'rollout' })}><Play /> Start rollout</button>
            : <p className="muted small">Start the {deployment.strategy.replace('_', '-')} rollout here once Argo CD has synced the deployment and it is verified healthy.</p>
        )}
        {rollout?.state === 'awaiting_approval' && canApproveRollouts(context.role) && (
          ownRelease
            ? <p className="muted small">You submitted this release, so someone else must approve its promotion.</p>
            : <RolloutActionButton choice="approve" onClick={() => setDialog({ kind: 'action', choice: 'approve' })} />
        )}
        {deployer && rollout && rolloutChoices(rollout).map((choice) => (
          <RolloutActionButton key={choice} choice={choice} onClick={() => setDialog({ kind: 'action', choice })} />
        ))}
      </>
  return (
    <>
      <PageHeader
        title={<span className="mono-title">{shortDigest(release.artifact_digest)}</span>}
        description={<>Release of <strong>{release.workload.name}</strong> · commit <code className="code-chip">{release.commit_sha.slice(0, 7)}</code></>}
        meta={<><StatusBadge state={release.state} /><span className="meta-item">Scan revision {release.evidence_revision}</span><span className="meta-item">Submitted by {release.created_by}</span><span className="meta-item"><Timestamp value={release.created_at} /></span></>}
        actions={<>
          {release.deployments.length > 0 && <a className="button button--secondary" href={href.service(release.workload.id)}><Activity /> Runtime health</a>}
          <a className="button button--secondary" href={href.compare(release.id)}><GitCompare /> Compare</a>
          {decision && <button type="button" className="button button--secondary" onClick={() => void download()} disabled={downloading}>{downloading ? <LoaderCircle className="spin" /> : <Download />} Evidence bundle</button>}
          {admin && <button type="button" className="button button--secondary" onClick={() => setHolding(true)}><Gavel /> {release.legal_hold ? 'Release hold' : 'Legal hold'}</button>}
          <a className="button button--secondary" href={href.releases()}><ArrowLeft /> All releases</a>
        </>}
      />
      {notice && <p className={`inline-alert inline-alert--${notice.tone} page-alert`} role={notice.tone === 'danger' ? 'alert' : 'status'}>{notice.tone === 'danger' ? <XCircle aria-hidden="true" /> : <ShieldCheck aria-hidden="true" />}{notice.text}</p>}
      {release.legal_hold && (
        <p className="inline-alert inline-alert--info page-alert" role="note">
          <Gavel aria-hidden="true" />
          <span><strong>On legal hold.</strong> {release.legal_hold_reason} Placed by {release.legal_hold_by}{release.legal_hold_at && <> <Timestamp value={release.legal_hold_at} /></>}. Retention will not prune this release's evidence.</span>
        </p>
      )}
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
          <DeliveryPanel deployment={deployment} rollout={rollout} ready={release.state === 'approved'} actions={deliveryActions} />
        </aside>
      </div>
      {dialog?.kind === 'deploy' && <DeployDialog context={context} release={release} onClose={() => setDialog(null)} onDone={(message) => void finish(message)} />}
      {dialog?.kind === 'rollout' && deployment && <StartRolloutDialog context={context} release={release} deployment={deployment} onClose={() => setDialog(null)} onDone={(message) => void finish(message)} />}
      {dialog?.kind === 'action' && rollout && <RolloutActionDialog context={context} rollout={rollout} choice={dialog.choice} onClose={() => setDialog(null)} onDone={(message) => void finish(message)} />}
      {holding && (
        <LegalHoldDialog
          context={context}
          release={release}
          onClose={() => setHolding(false)}
          onSaved={(next) => {
            setHolding(false)
            setState({ status: 'ready', release: next })
            setNotice({ tone: 'success', text: next.legal_hold ? 'Legal hold placed. The evidence will be kept until it is released.' : 'Legal hold released. Normal retention applies again.' })
          }}
        />
      )}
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

function LegalHoldDialog({ context, release, onClose, onSaved }: { context: TenantContext; release: ReleaseDetail; onClose: () => void; onSaved: (release: ReleaseDetail) => void }) {
  const placing = !release.legal_hold
  const [reason, setReason] = useState('')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function save() {
    setSaving(true)
    setError(null)
    try {
      onSaved(await setLegalHold(context, release.id, placing, placing ? reason.trim() : null))
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'The legal hold could not be changed.')
      setSaving(false)
    }
  }

  return (
    <Modal
      title={placing ? 'Place a legal hold?' : 'Release the legal hold?'}
      description={placing ? 'Use this when the release is part of an incident, audit or legal matter.' : undefined}
      onClose={onClose}
      footer={<>
        <button type="button" className="button button--secondary" onClick={onClose}>Cancel</button>
        <button type="button" className={`button ${placing ? 'button--primary' : 'button--danger'}`} disabled={saving || (placing && reason.trim().length < 3)} onClick={() => void save()}>{saving ? <LoaderCircle className="spin" /> : <Gavel />}{placing ? 'Place hold' : 'Release hold'}</button>
      </>}
    >
      <div className="form-stack">
        {error && <p className="inline-alert inline-alert--danger" role="alert"><XCircle aria-hidden="true" />{error}</p>}
        <ul className="consequence-list" aria-label="What will happen">
          {placing
            ? <><li>Retention never prunes this release's raw scan reports while the hold lasts.</li><li>The hold, your name and your reason are recorded in the audit log.</li></>
            : <><li>This release's evidence becomes subject to normal retention again.</li><li>Raw reports older than the retention window can be pruned the next time an admin applies retention.</li></>}
        </ul>
        {placing && (
          <div className="field">
            <label htmlFor="hold-reason">Why is this release held?</label>
            <textarea id="hold-reason" rows={3} maxLength={500} value={reason} onChange={(event) => setReason(event.target.value)} placeholder="For example: evidence for incident INC-42." />
          </div>
        )}
      </div>
    </Modal>
  )
}

import { ArrowRight, CheckCircle2, Inbox as InboxIcon, Info, LoaderCircle, Rocket, RotateCcw, TriangleAlert, XCircle } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import { acknowledgeAlert, ApiError, approveRollout, getInbox } from '../api'
import { Card, EmptyState, Modal, PageHeader, SkeletonRows, Timestamp } from '../components/ui'
import { shortDigest } from '../format'
import { href } from '../router'
import type { InboxItem, TenantContext } from '../types'

const SECTIONS: { kind: InboxItem['kind']; title: string; description: string; icon: ReactNode }[] = [
  { kind: 'rollout_approval', title: 'Approve a rollout', description: 'Runtime checks passed; a person other than the release author must approve full traffic.', icon: <Rocket /> },
  { kind: 'rollback_recommended', title: 'Decide on a rollback', description: 'A service broke an objective right after a deploy. Roll back from the release page, or acknowledge if it is expected.', icon: <RotateCcw /> },
  { kind: 'release_review', title: 'Review warnings', description: 'Mandatory gates passed but reviewable warnings remain. New evidence is needed before these can ship.', icon: <TriangleAlert /> },
]

export function InboxPage({ context, version, onChange, onUnauthorized }: { context: TenantContext; version: number; onChange: () => void; onUnauthorized: () => void }) {
  const [items, setItems] = useState<InboxItem[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [approving, setApproving] = useState<InboxItem | null>(null)
  const [busy, setBusy] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  const load = useCallback(async () => {
    try {
      setItems(await getInbox(context))
      setError(null)
    } catch (reason) {
      if (reason instanceof ApiError && reason.status === 401) return onUnauthorized()
      setError(reason instanceof ApiError ? reason.message : 'The inbox could not be loaded.')
    }
  }, [context, onUnauthorized])

  useEffect(() => {
    // Fetching server state is the intended external synchronization for this page.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void load()
  }, [load, version])

  function done(message: string) {
    setNotice(message)
    void load()
    onChange()
  }

  async function acknowledge(item: InboxItem) {
    setBusy(item.id)
    setError(null)
    try {
      const ids = item.alert_ids?.length ? item.alert_ids : [item.id]
      for (const id of ids) {
        try {
          await acknowledgeAlert(context, id)
        } catch (reason) {
          // Someone else may have acknowledged one of them meanwhile; that is the same outcome.
          if (!(reason instanceof ApiError && reason.status === 409)) throw reason
        }
      }
      done(`${ids.length === 1 ? 'The alert' : `All ${ids.length} alerts`} on ${item.workload_name} ${ids.length === 1 ? 'is' : 'are'} acknowledged. They stay on the service until its objectives are met again.`)
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'The alert could not be acknowledged.')
    } finally {
      setBusy(null)
    }
  }

  const all = items ?? []
  return (
    <>
      <PageHeader title="Inbox" description="Everything in your organization that is waiting on a person, oldest first. Items you cannot act on say why." />
      {notice && <p className="inline-alert inline-alert--success page-alert" role="status"><CheckCircle2 aria-hidden="true" />{notice}</p>}
      {error && <p className="inline-alert inline-alert--danger page-alert" role="alert"><XCircle aria-hidden="true" />{error} <button className="text-button" onClick={() => void load()}>Retry</button></p>}
      {items === null && !error ? (
        <Card><SkeletonRows rows={4} label="Loading inbox" /></Card>
      ) : items !== null && all.length === 0 ? (
        <Card><EmptyState icon={<InboxIcon />} title="Nothing is waiting on anyone">Rollouts that need approval, recommended rollbacks and releases with warnings appear here.</EmptyState></Card>
      ) : (
        SECTIONS.map((section) => {
          const entries = all.filter((item) => item.kind === section.kind)
          if (entries.length === 0) return null
          return (
            <Card key={section.kind} id={`inbox-${section.kind}`} title={<span className="title-with-icon">{section.icon}{section.title} <span className="count">{entries.length}</span></span>} description={section.description} flush>
              <ul className="inbox-list" aria-label={section.title}>
                {entries.map((item) => (
                  <li key={item.id} className="inbox-item">
                    <div className="inbox-item__text">
                      <strong>{item.title}</strong>
                      <span>{item.detail}</span>
                      <small className="muted">
                        {item.team_name ?? 'Shared'}
                        {item.environment && <> · {item.environment}</>}
                        {item.artifact_digest && <> · <code className="code-chip">{shortDigest(item.artifact_digest)}</code></>}
                        {' · '}requested by {item.requested_by} · waiting since <Timestamp value={item.waiting_since} />
                      </small>
                      {item.blocked_reason && <small className="inbox-item__blocked"><Info aria-hidden="true" />{item.blocked_reason}</small>}
                    </div>
                    <div className="inbox-item__actions">
                      {item.kind === 'rollout_approval' && item.can_act && (
                        <button type="button" className="button button--primary button--sm" onClick={() => setApproving(item)}><Rocket /> Approve promotion</button>
                      )}
                      {item.kind === 'rollback_recommended' && item.can_act && (
                        <button type="button" className="button button--secondary button--sm" disabled={busy === item.id} onClick={() => void acknowledge(item)}>
                          {busy === item.id ? <LoaderCircle className="spin" /> : null}Acknowledge
                        </button>
                      )}
                      {item.kind === 'rollback_recommended' && <a className="button button--ghost button--sm" href={href.service(item.workload_id)}>Service health</a>}
                      {item.release_id && <a className="button button--ghost button--sm" href={href.release(item.release_id)}>Open the release <ArrowRight /></a>}
                    </div>
                  </li>
                ))}
              </ul>
            </Card>
          )
        })
      )}
      {approving && (
        <ApproveDialog
          context={context}
          item={approving}
          onClose={() => setApproving(null)}
          onApproved={() => {
            setApproving(null)
            done(`${approving.workload_name} is promoted to 100% of traffic.`)
          }}
        />
      )}
    </>
  )
}

function ApproveDialog({ context, item, onClose, onApproved }: { context: TenantContext; item: InboxItem; onClose: () => void; onApproved: () => void }) {
  const [reason, setReason] = useState('')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function submit(event: FormEvent) {
    event.preventDefault()
    setSaving(true)
    setError(null)
    try {
      await approveRollout(context, item.id, reason.trim())
      onApproved()
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'The rollout could not be approved.')
      setSaving(false)
    }
  }

  return (
    <Modal
      title={`Approve ${item.workload_name}?`}
      description="Promotion sends all traffic to the new version. Your name and reason are recorded in the audit log."
      onClose={onClose}
      footer={<>
        <button type="button" className="button button--secondary" onClick={onClose}>Cancel</button>
        <button type="submit" form="approve-form" className="button button--primary" disabled={saving || reason.trim().length < 5}>{saving ? <LoaderCircle className="spin" /> : <Rocket />} Approve promotion</button>
      </>}
    >
      <form id="approve-form" className="form-stack" onSubmit={(event) => void submit(event)}>
        {error && <p className="inline-alert inline-alert--danger" role="alert"><XCircle aria-hidden="true" />{error}</p>}
        <ul className="consequence-list" aria-label="What will happen">
          <li>The new version {item.artifact_digest ? shortDigest(item.artifact_digest) : ''} receives 100% of {item.environment ?? 'its'} traffic.</li>
          <li>The previous version stops serving; you can still roll back from the release page.</li>
        </ul>
        <div className="field">
          <label htmlFor="approval-reason">Why is it safe to promote?</label>
          <textarea id="approval-reason" rows={3} value={reason} onChange={(event) => setReason(event.target.value)} minLength={5} maxLength={500} placeholder="For example: checked the canary dashboards and the error budget." required />
          <small className="field__hint">At least 5 characters.</small>
        </div>
      </form>
    </Modal>
  )
}

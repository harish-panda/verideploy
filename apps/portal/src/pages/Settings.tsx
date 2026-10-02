import { Archive, CheckCircle2, KeyRound, LoaderCircle, LockKeyhole, UsersRound, XCircle } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { ApiError, applyRetention, changePassword, getRetentionPreview, getTenantControls, updateTenantControls } from '../api'
import { TeamPanel } from '../components/TeamPanel'
import { RequireMfaSetting, TwoStepSettings } from '../components/TwoStep'
import { ConfirmDialog, CopyButton, PageHeader, SkeletonRows, Timestamp } from '../components/ui'
import { canManageMembers, ROLE_LABELS } from '../roles'
import { href } from '../router'
import type { RetentionPreview, TenantContext, TenantControls } from '../types'

export function MembersPage({ context }: { context: TenantContext }) {
  return (
    <>
      <PageHeader title="Members" description={`People who can sign in to ${context.name}, and what each of them can do.`} />
      {canManageMembers(context.role) ? (
        <TeamPanel context={context} />
      ) : (
        <section className="card" aria-labelledby="team-title">
          <div className="card__header"><div><h2 id="team-title">Members</h2><p>Only admins can see and add members.</p></div><LockKeyhole className="muted-icon" aria-hidden="true" /></div>
        </section>
      )}
    </>
  )
}

export function SettingsPage({ context, onSessionChange }: { context: TenantContext; onSessionChange: (next: TenantContext) => void }) {
  return (
    <>
      <PageHeader title="Settings" description="Your organization, your account and your password." />
      <div className="settings-grid">
        <section className="card" aria-labelledby="organization-title">
          <div className="card__header"><div><h2 id="organization-title">Organization</h2><p>Share the short name with teammates so they can sign in.</p></div></div>
          <div className="card__body">
            <dl className="detail-list">
              <div><dt>Name</dt><dd>{context.name}</dd></div>
              {context.slug && <div><dt>Short name</dt><dd className="with-action"><code>{context.slug}</code><CopyButton value={context.slug} label="organization short name" /></dd></div>}
              <div><dt>Internal ID</dt><dd className="with-action"><code>{context.id}</code><CopyButton value={context.id} label="organization ID" /></dd></div>
            </dl>
          </div>
        </section>
        <section className="card" aria-labelledby="account-title">
          <div className="card__header"><div><h2 id="account-title">Your account</h2><p>How you are signed in right now.</p></div></div>
          <div className="card__body">
            <dl className="detail-list">
              {context.displayName && <div><dt>Name</dt><dd>{context.displayName}</dd></div>}
              <div><dt>Email</dt><dd>{context.actor}</dd></div>
              <div><dt>Role</dt><dd>{context.role ? ROLE_LABELS[context.role] : 'Unknown'}</dd></div>
              {context.expiresAt && <div><dt>Session ends</dt><dd>{new Date(context.expiresAt * 1000).toLocaleString()}</dd></div>}
            </dl>
          </div>
        </section>
      </div>
      <TwoStepSettings context={context} onSessionChange={onSessionChange} />
      {canManageMembers(context.role) && <RequireMfaSetting context={context} />}
      <TeamOwnershipSetting context={context} />
      <RetentionSetting context={context} />
      <ChangePassword context={context} />
    </>
  )
}

function ChangePassword({ context }: { context: TenantContext }) {
  const [current, setCurrent] = useState('')
  const [next, setNext] = useState('')
  const [confirm, setConfirm] = useState('')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [done, setDone] = useState(false)

  async function submit(event: FormEvent) {
    event.preventDefault()
    setError(null)
    setDone(false)
    if (next !== confirm) {
      setError('The new passwords do not match.')
      return
    }
    setSaving(true)
    try {
      await changePassword(context, current, next)
      setDone(true)
      setCurrent('')
      setNext('')
      setConfirm('')
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'Your password could not be changed.')
    } finally {
      setSaving(false)
    }
  }

  return (
    <section className="card" aria-labelledby="password-title">
      <div className="card__header"><div><h2 id="password-title">Change password</h2><p>Use at least 12 characters. You stay signed in on this device.</p></div><KeyRound className="muted-icon" aria-hidden="true" /></div>
      <div className="card__body">
        <form className="form-stack password-form" onSubmit={(event) => void submit(event)}>
          {error && <p className="inline-alert inline-alert--danger" role="alert"><XCircle aria-hidden="true" />{error}</p>}
          {done && <p className="inline-alert inline-alert--success" role="status"><CheckCircle2 aria-hidden="true" />Your password was changed.</p>}
          <div className="field"><label htmlFor="current-password">Current password</label><input id="current-password" type="password" autoComplete="current-password" value={current} onChange={(event) => setCurrent(event.target.value)} required /></div>
          <div className="field-row">
            <div className="field"><label htmlFor="new-password">New password</label><input id="new-password" type="password" autoComplete="new-password" value={next} onChange={(event) => setNext(event.target.value)} minLength={12} maxLength={128} required /></div>
            <div className="field"><label htmlFor="confirm-password">Confirm new password</label><input id="confirm-password" type="password" autoComplete="new-password" value={confirm} onChange={(event) => setConfirm(event.target.value)} minLength={12} maxLength={128} required /></div>
          </div>
          <div><button className="button button--primary" disabled={saving}>{saving ? <LoaderCircle className="spin" /> : null}{saving ? 'Saving…' : 'Update password'}</button></div>
        </form>
      </div>
    </section>
  )
}

function TeamOwnershipSetting({ context }: { context: TenantContext }) {
  const [controls, setControls] = useState<TenantControls | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [confirming, setConfirming] = useState(false)
  const admin = canManageMembers(context.role)

  const load = useCallback(async () => {
    setError(null)
    try {
      setControls(await getTenantControls(context))
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'Organization policy could not be loaded.')
    }
  }, [context])

  useEffect(() => {
    // Fetching server state is the intended external synchronization for this card.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void load()
  }, [load])

  const required = controls?.require_team_ownership ?? false
  return (
    <section className="card" aria-labelledby="ownership-title">
      <div className="card__header">
        <div><h2 id="ownership-title">Team ownership</h2><p>Whether developers may work on projects that no team owns.</p></div>
        <UsersRound className="muted-icon" aria-hidden="true" />
      </div>
      <div className="card__body">
        {error ? (
          <p className="inline-alert inline-alert--danger" role="alert"><XCircle aria-hidden="true" />{error} <button className="text-button" onClick={() => void load()}>Retry</button></p>
        ) : controls === null ? (
          <SkeletonRows rows={2} label="Loading organization policy" />
        ) : (
          <div className="setting-row">
            <div>
              <strong>{required ? 'Every project must have an owning team' : 'Shared projects are allowed'}</strong>
              <p className="muted">
                {required
                  ? 'Developers can only change projects owned by one of their teams. Admins can still work on shared projects and assign owners.'
                  : 'Team-owned projects are always limited to their team. Projects without an owner can be changed by any developer.'}
                {' '}<a href={href.services}>See which projects are shared</a>.
              </p>
              {controls.updated_by && <small className="muted">Last changed by {controls.updated_by}</small>}
            </div>
            {admin ? (
              <button type="button" role="switch" aria-checked={required} aria-label="Require team ownership" className={`switch ${required ? 'is-on' : ''}`} onClick={() => setConfirming(true)}><span aria-hidden="true" /></button>
            ) : (
              <span className="pill pill--neutral">{required ? 'Required' : 'Optional'}</span>
            )}
          </div>
        )}
      </div>
      {confirming && controls && (
        <ConfirmDialog
          title={required ? 'Allow shared projects again?' : 'Require team ownership?'}
          consequences={required ? [
            'Any developer will be able to change projects that have no owning team.',
            'Team-owned projects stay limited to their own team.',
          ] : [
            'Developers will be refused on every project that has no owning team, starting with their next request.',
            'New projects created by developers must belong to one of their teams.',
            'Admins keep access and can assign owners from Services.',
          ]}
          confirmLabel={required ? 'Allow shared projects' : 'Require ownership'}
          tone="primary"
          onClose={() => setConfirming(false)}
          onConfirm={async () => {
            setControls(await updateTenantControls(context, { require_team_ownership: !required }))
            setConfirming(false)
          }}
        />
      )}
    </section>
  )
}

function RetentionSetting({ context }: { context: TenantContext }) {
  const [preview, setPreview] = useState<RetentionPreview | null>(null)
  const [controls, setControls] = useState<TenantControls | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [confirming, setConfirming] = useState(false)
  const [result, setResult] = useState<string | null>(null)
  const admin = canManageMembers(context.role)

  const load = useCallback(async () => {
    setError(null)
    try {
      const [nextPreview, nextControls] = await Promise.all([getRetentionPreview(context), getTenantControls(context)])
      setPreview(nextPreview)
      setControls(nextControls)
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'Retention could not be loaded.')
    }
  }, [context])

  useEffect(() => {
    // Fetching server state is the intended external synchronization for this card.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void load()
  }, [load])

  return (
    <section className="card" aria-labelledby="retention-title">
      <div className="card__header">
        <div><h2 id="retention-title">Evidence retention</h2><p>Old raw scan reports are removed; their hashes, facts and every decision are kept.</p></div>
        <Archive className="muted-icon" aria-hidden="true" />
      </div>
      <div className="card__body">
        {result && <p className="inline-alert inline-alert--success" role="status"><CheckCircle2 aria-hidden="true" />{result}</p>}
        {error ? (
          <p className="inline-alert inline-alert--danger" role="alert"><XCircle aria-hidden="true" />{error} <button className="text-button" onClick={() => void load()}>Retry</button></p>
        ) : preview === null || controls === null ? (
          <SkeletonRows rows={2} label="Loading retention" />
        ) : (
          <div className="setting-row">
            <dl className="detail-list retention-list">
              <div><dt>Keep raw reports for</dt><dd>{controls.evidence_retention_days} days (before <Timestamp value={preview.evidence_cutoff} />)</dd></div>
              <div><dt>Ready to prune</dt><dd>{preview.evidence_candidates} scan report{preview.evidence_candidates === 1 ? '' : 's'}</dd></div>
              <div><dt>Kept by legal holds</dt><dd>{preview.evidence_held}</dd></div>
              <div><dt>Already pruned</dt><dd>{preview.evidence_pruned}</dd></div>
              <div><dt>Audit events</dt><dd>Never deleted, so the hash chain stays whole; {preview.audit_candidates} are older than {controls.audit_retention_days} days. Export them from the Audit log to archive them.</dd></div>
            </dl>
            {admin && <button type="button" className="button button--secondary" disabled={preview.evidence_candidates === 0} onClick={() => setConfirming(true)}><Archive /> Apply retention</button>}
          </div>
        )}
      </div>
      {confirming && preview && (
        <ConfirmDialog
          title={`Prune ${preview.evidence_candidates} old scan report${preview.evidence_candidates === 1 ? '' : 's'}?`}
          consequences={[
            'The raw reports are deleted and cannot be downloaded again.',
            'Content hashes, summary facts and every decision stay, so past decisions remain explainable.',
            `${preview.evidence_held} report${preview.evidence_held === 1 ? '' : 's'} on legal hold will be kept.`,
            'Evidence bundles of pruned releases will show the reports as pruned.',
          ]}
          confirmLabel="Prune reports"
          onClose={() => setConfirming(false)}
          onConfirm={async () => {
            const applied = await applyRetention(context)
            setConfirming(false)
            setResult(`Pruned ${applied.evidence_pruned} report${applied.evidence_pruned === 1 ? '' : 's'}; ${applied.evidence_held} kept by legal holds.`)
            void load()
          }}
        />
      )}
    </section>
  )
}

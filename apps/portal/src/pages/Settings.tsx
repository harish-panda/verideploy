import { CheckCircle2, KeyRound, LoaderCircle, LockKeyhole, XCircle } from 'lucide-react'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { ApiError, changePassword } from '../api'
import { TeamPanel } from '../components/TeamPanel'
import { CopyButton, PageHeader } from '../components/ui'
import { canManageMembers, ROLE_LABELS } from '../roles'
import type { TenantContext } from '../types'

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

export function SettingsPage({ context }: { context: TenantContext }) {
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

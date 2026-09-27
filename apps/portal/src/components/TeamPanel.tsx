import { CheckCircle2, LoaderCircle, TriangleAlert, UserPlus, Users, XCircle } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { ApiError, createUser, listUsers } from '../api'
import { initials } from '../format'
import { MEMBER_ROLES, ROLE_LABELS } from '../roles'
import type { MemberRole, PortalUser, TenantContext } from '../types'
import { EmptyState, Modal, RadioCards, SkeletonRows, Timestamp } from './ui'

export function TeamPanel({ context }: { context: TenantContext }) {
  const [members, setMembers] = useState<PortalUser[] | null>(null)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [adding, setAdding] = useState(false)
  const [added, setAdded] = useState<string | null>(null)

  const load = useCallback(async () => {
    setLoadError(null)
    try {
      setMembers(await listUsers(context))
    } catch (reason) {
      setLoadError(reason instanceof ApiError ? reason.message : 'Team members could not be loaded.')
    }
  }, [context])

  useEffect(() => {
    // Fetching server state is the intended external synchronization for this panel.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void load()
  }, [load])

  function onCreated(member: PortalUser) {
    setMembers((current) => [...(current ?? []), member])
    setAdded(`${member.email} can now sign in as ${ROLE_LABELS[member.role]}.`)
    setAdding(false)
  }

  return (
    <section className="card card--flush card--fill team-panel" id="team" aria-labelledby="team-title">
      <div className="card__header">
        <div>
          <h2 id="team-title">All members</h2>
          <p>{members ? `${members.length} ${members.length === 1 ? 'person' : 'people'} can sign in to this organization.` : 'People who can sign in to this organization.'}</p>
        </div>
        <div className="card__actions">
          <button type="button" className="button button--primary" onClick={() => { setAdded(null); setAdding(true) }}><UserPlus /> Add member</button>
        </div>
      </div>
      {added && <p className="inline-alert inline-alert--success card__notice" role="status"><CheckCircle2 aria-hidden="true" />{added}</p>}
      <div aria-live="polite">
        {loadError ? (
          <div className="card__body">
            <p className="inline-alert inline-alert--danger" role="alert"><XCircle aria-hidden="true" />{loadError} <button className="text-button" onClick={() => void load()}>Retry</button></p>
          </div>
        ) : members === null ? (
          <div className="card__body"><SkeletonRows rows={3} label="Loading team members" /></div>
        ) : members.length === 0 ? (
          <div className="card__body"><EmptyState icon={<Users />} title="No members yet.">Add teammates so each person signs in with their own role.</EmptyState></div>
        ) : (
          <div className="table-wrap">
            <table className="data-table" aria-label="Organization members">
              <thead><tr><th scope="col">Member</th><th scope="col">Role</th><th scope="col">Added by</th><th scope="col">Last sign-in</th></tr></thead>
              <tbody>
                {members.map((member) => (
                  <tr key={member.id}>
                    <td>
                      <span className="member">
                        <span className="avatar" aria-hidden="true">{initials(member.display_name)}</span>
                        <span className="member__text"><strong>{member.display_name}{member.email === context.actor ? ' (you)' : ''}</strong><small>{member.email}</small></span>
                      </span>
                    </td>
                    <td><span className={`pill ${member.role === 'tenant_admin' ? 'pill--brand' : 'pill--neutral'}`}>{ROLE_LABELS[member.role]}</span></td>
                    <td className="muted">{member.created_by ?? '—'}</td>
                    <td className="muted nowrap">{member.last_login_at ? <Timestamp value={member.last_login_at} /> : 'Never signed in'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
      {adding && <AddMemberDialog context={context} onClose={() => setAdding(false)} onCreated={onCreated} />}
    </section>
  )
}

function AddMemberDialog({ context, onClose, onCreated }: { context: TenantContext; onClose: () => void; onCreated: (member: PortalUser) => void }) {
  const [email, setEmail] = useState('')
  const [displayName, setDisplayName] = useState('')
  const [password, setPassword] = useState('')
  const [role, setRole] = useState<MemberRole>('developer')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function submit(event: FormEvent) {
    event.preventDefault()
    setSaving(true)
    setError(null)
    try {
      onCreated(await createUser(context, { email: email.trim(), displayName: displayName.trim(), password, role }))
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'The member could not be added.')
      setSaving(false)
    }
  }

  return (
    <Modal
      title="Add a member"
      description="They sign in with your organization's short name, their email and the password you set here."
      onClose={onClose}
      footer={<>
        <button type="button" className="button button--secondary" onClick={onClose}>Cancel</button>
        <button type="submit" form="add-member-form" className="button button--primary" disabled={saving}>{saving ? <LoaderCircle className="spin" /> : <UserPlus />} {saving ? 'Creating…' : 'Create account'}</button>
      </>}
    >
      <form id="add-member-form" className="form-stack" onSubmit={(event) => void submit(event)}>
        {error && <p className="inline-alert inline-alert--danger" role="alert"><XCircle aria-hidden="true" />{error}</p>}
        <div className="field"><label htmlFor="member-name">Name</label><input id="member-name" value={displayName} onChange={(event) => setDisplayName(event.target.value)} required /></div>
        <div className="field"><label htmlFor="member-email">Email</label><input id="member-email" type="email" autoComplete="off" value={email} onChange={(event) => setEmail(event.target.value)} maxLength={120} required /></div>
        <div className="field">
          <label htmlFor="member-password">Initial password</label>
          <input id="member-password" type="password" autoComplete="new-password" aria-describedby="member-password-hint" value={password} onChange={(event) => setPassword(event.target.value)} minLength={12} maxLength={128} required />
          <small id="member-password-hint" className="field__hint">At least 12 characters. Share it privately; they can change it in Settings.</small>
        </div>
        <RadioCards
          name="member-role"
          legend="Role"
          value={role}
          onChange={setRole}
          options={MEMBER_ROLES.map((option) => ({ value: option.role, label: ROLE_LABELS[option.role], description: option.summary, warning: option.role === 'tenant_admin' }))}
        />
        {role === 'tenant_admin' && <p className="inline-alert inline-alert--warning" role="note"><TriangleAlert aria-hidden="true" />Admins can add and remove access for everyone in this organization. Only choose this for people you trust with that.</p>}
      </form>
    </Modal>
  )
}

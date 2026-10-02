import { CheckCircle2, LoaderCircle, Smartphone, SmartphoneNfc, TriangleAlert, UserCheck, UserCog, UserPlus, Users, UserX, XCircle } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { ApiError, createUser, listUsers, resetMemberMfa, updateUser } from '../api'
import { initials } from '../format'
import { MEMBER_ROLES, ROLE_LABELS } from '../roles'
import type { MemberRole, PortalUser, TenantContext } from '../types'
import { ConfirmDialog, EmptyState, Modal, RadioCards, SkeletonRows, Timestamp } from './ui'

export function TeamPanel({ context }: { context: TenantContext }) {
  const [members, setMembers] = useState<PortalUser[] | null>(null)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [adding, setAdding] = useState(false)
  const [added, setAdded] = useState<string | null>(null)
  const [changingRole, setChangingRole] = useState<PortalUser | null>(null)
  const [toggling, setToggling] = useState<PortalUser | null>(null)
  const [resetting, setResetting] = useState<PortalUser | null>(null)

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

  function replace(member: PortalUser, message: string) {
    setMembers((current) => (current ?? []).map((item) => (item.id === member.id ? member : item)))
    setAdded(message)
  }

  // Your own account and super admins are managed elsewhere, so they get no row actions.
  const editable = (member: PortalUser) => member.email !== context.actor && member.role !== 'platform_admin'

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
              <thead><tr><th scope="col">Member</th><th scope="col">Role</th><th scope="col">Status</th><th scope="col" className="hide-sm">Two-step</th><th scope="col" className="hide-sm">Added by</th><th scope="col" className="hide-sm">Last sign-in</th><th scope="col"><span className="sr-only">Actions</span></th></tr></thead>
              <tbody>
                {members.map((member) => (
                  <tr key={member.id} className={member.is_active ? undefined : 'row--muted'}>
                    <td>
                      <span className="member">
                        <span className="avatar" aria-hidden="true">{initials(member.display_name)}</span>
                        <span className="member__text"><strong>{member.display_name}{member.email === context.actor ? ' (you)' : ''}</strong><small>{member.email}</small></span>
                      </span>
                    </td>
                    <td><span className={`pill ${member.role === 'tenant_admin' ? 'pill--brand' : 'pill--neutral'}`}>{ROLE_LABELS[member.role]}</span></td>
                    <td>{member.is_active ? <span className="pill pill--success">Active</span> : <span className="pill pill--danger">Deactivated</span>}</td>
                    <td className="hide-sm">{member.mfa_enabled ? <span className="pill pill--success"><Smartphone aria-hidden="true" /> On</span> : <span className="pill pill--neutral">Off</span>}</td>
                    <td className="muted hide-sm">{member.created_by ?? '—'}</td>
                    <td className="muted nowrap hide-sm">{member.last_login_at ? <Timestamp value={member.last_login_at} /> : 'Never signed in'}</td>
                    <td className="cell-actions">
                      {editable(member) && (
                        <span className="row-actions">
                          <button type="button" className="icon-button icon-button--sm" onClick={() => { setAdded(null); setChangingRole(member) }} aria-label={`Change role of ${member.display_name}`} title="Change role"><UserCog /></button>
                          {member.mfa_enabled && <button type="button" className="icon-button icon-button--sm" onClick={() => { setAdded(null); setResetting(member) }} aria-label={`Reset two-step sign-in for ${member.display_name}`} title="Reset two-step sign-in"><SmartphoneNfc /></button>}
                          <button type="button" className="icon-button icon-button--sm" onClick={() => { setAdded(null); setToggling(member) }} aria-label={`${member.is_active ? 'Deactivate' : 'Reactivate'} ${member.display_name}`} title={member.is_active ? 'Deactivate' : 'Reactivate'}>{member.is_active ? <UserX /> : <UserCheck />}</button>
                        </span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
      {adding && <AddMemberDialog context={context} onClose={() => setAdding(false)} onCreated={onCreated} />}
      {changingRole && (
        <ChangeRoleDialog
          context={context}
          member={changingRole}
          onClose={() => setChangingRole(null)}
          onSaved={(member) => { setChangingRole(null); replace(member, `${member.display_name} is now ${ROLE_LABELS[member.role]}.`) }}
        />
      )}
      {resetting && (
        <ConfirmDialog
          title={`Reset two-step sign-in for ${resetting.display_name}?`}
          consequences={[
            'Their authenticator app and recovery codes stop working at once.',
            'They sign in with their password and set two-step sign-in up again; if your organization requires it, they must do so before anything else.',
            'Only do this after confirming who is asking, for example by a call: a reset is how an attacker with a stolen password would get in.',
          ]}
          confirmLabel="Reset two-step sign-in"
          tone="danger"
          onClose={() => setResetting(null)}
          onConfirm={async () => {
            const member = await resetMemberMfa(context, resetting.id)
            setResetting(null)
            replace(member, `${member.display_name} can set up two-step sign-in again.`)
          }}
        />
      )}
      {toggling && (
        <ConfirmDialog
          title={toggling.is_active ? `Deactivate ${toggling.display_name}?` : `Reactivate ${toggling.display_name}?`}
          consequences={toggling.is_active ? [
            'They are signed out everywhere right away and cannot sign in again.',
            'They lose the rights of every team they belong to, but stay listed so you can restore them.',
            'Their releases, approvals and audit history are kept.',
          ] : [
            'They can sign in again with their existing password.',
            'Their previous team memberships and role apply again.',
          ]}
          confirmLabel={toggling.is_active ? 'Deactivate member' : 'Reactivate member'}
          tone={toggling.is_active ? 'danger' : 'primary'}
          onClose={() => setToggling(null)}
          onConfirm={async () => {
            const member = await updateUser(context, toggling.id, { is_active: !toggling.is_active })
            setToggling(null)
            replace(member, member.is_active ? `${member.display_name} can sign in again.` : `${member.display_name} has been deactivated and signed out.`)
          }}
        />
      )}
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

function ChangeRoleDialog({ context, member, onClose, onSaved }: { context: TenantContext; member: PortalUser; onClose: () => void; onSaved: (member: PortalUser) => void }) {
  const [role, setRole] = useState<MemberRole>(member.role as MemberRole)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function save() {
    setSaving(true)
    setError(null)
    try {
      onSaved(await updateUser(context, member.id, { role }))
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'The role could not be changed.')
      setSaving(false)
    }
  }

  return (
    <Modal
      title={`Change role of ${member.display_name}`}
      description="The new role applies from their next request. Team memberships are kept."
      onClose={onClose}
      footer={<>
        <button type="button" className="button button--secondary" onClick={onClose}>Cancel</button>
        <button type="button" className="button button--primary" disabled={saving || role === member.role} onClick={() => void save()}>{saving ? <LoaderCircle className="spin" /> : null}Save role</button>
      </>}
    >
      <div className="form-stack">
        {error && <p className="inline-alert inline-alert--danger" role="alert"><XCircle aria-hidden="true" />{error}</p>}
        <RadioCards
          name="change-role"
          legend="Role"
          value={role}
          onChange={setRole}
          options={MEMBER_ROLES.map((option) => ({ value: option.role, label: ROLE_LABELS[option.role], description: option.summary, warning: option.role === 'tenant_admin' }))}
        />
        {role === 'tenant_admin' && role !== member.role && <p className="inline-alert inline-alert--warning" role="note"><TriangleAlert aria-hidden="true" />Admins can change every team's services and every member's access.</p>}
      </div>
    </Modal>
  )
}

import { Boxes, CheckCircle2, ChevronRight, LoaderCircle, Plus, Search, ShieldCheck, ShieldX, UserMinus, UserPlus, Users, UsersRound, XCircle } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { addTeamMember, ApiError, createTeam, getTeam, listDirectory, listTeams, removeTeamMember, updateTeamMember } from '../api'
import { serviceRows } from '../catalog'
import { ServiceTable } from '../components/Catalog'
import { RegisterServiceDialog } from '../components/RegisterServiceDialog'
import { Card, ConfirmDialog, EmptyState, Modal, PageHeader, RadioCards, Select, SkeletonRows, Timestamp } from '../components/ui'
import { initials } from '../format'
import { canDeploy, canManageTeamMembers, canManageTeams, ROLE_LABELS, TEAM_ROLE_LABELS, TEAM_ROLES } from '../roles'
import { registeredNotice } from '../serviceProfile'
import { href, navigate } from '../router'
import type { DirectoryUser, Team, TeamDetail, TeamMember, TeamRole, TenantContext } from '../types'
import { Kpi } from './Overview'

function toSlug(name: string) {
  return name.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 63)
}

export function TeamsPage({ context, onUnauthorized }: { context: TenantContext; onUnauthorized: () => void }) {
  const [teams, setTeams] = useState<Team[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [creating, setCreating] = useState(false)
  const [query, setQuery] = useState('')

  const load = useCallback(async () => {
    setError(null)
    try {
      setTeams(await listTeams(context))
    } catch (reason) {
      if (reason instanceof ApiError && reason.status === 401) return onUnauthorized()
      setError(reason instanceof ApiError ? reason.message : 'Teams could not be loaded.')
    }
  }, [context, onUnauthorized])

  useEffect(() => {
    // Fetching server state is the intended external synchronization for this page.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void load()
  }, [load])

  const needle = query.trim().toLowerCase()
  const visible = (teams ?? []).filter((team) => !needle || team.name.toLowerCase().includes(needle) || team.slug.includes(needle))
  const admin = canManageTeams(context.role)

  return (
    <>
      <PageHeader
        title="Teams"
        description="Each team owns its projects. Developers can only release and deploy their own team's services, while admins and approvers govern every team."
        actions={admin ? <button type="button" className="button button--primary" onClick={() => setCreating(true)}><Plus /> New team</button> : undefined}
      />
      <section className="card card--flush card--fill" aria-label="Teams">
        <div className="card__toolbar card__toolbar--split">
          <label className="search">
            <Search aria-hidden="true" />
            <span className="sr-only">Search teams</span>
            <input type="search" placeholder="Search team name" value={query} onChange={(event) => setQuery(event.target.value)} />
          </label>
          <span className="muted small">{teams ? `${visible.length} of ${teams.length} teams` : ''}</span>
        </div>
        {error ? (
          <div className="card__body"><p className="inline-alert inline-alert--danger" role="alert"><XCircle aria-hidden="true" />{error} <button className="text-button" onClick={() => void load()}>Retry</button></p></div>
        ) : teams === null ? (
          <div className="card__body"><SkeletonRows rows={3} label="Loading teams" /></div>
        ) : teams.length === 0 ? (
          <div className="card__body">
            <EmptyState icon={<UsersRound />} title="No teams yet">
              {admin ? 'Create a team for each group that ships its own services, then add its members.' : 'An admin has not created any teams yet.'}
            </EmptyState>
          </div>
        ) : visible.length === 0 ? (
          <div className="card__body"><EmptyState icon={<Search />} title="No matching teams">Try another name.</EmptyState></div>
        ) : (
          <div className="table-wrap">
            <table className="data-table data-table--interactive" aria-label="Teams">
              <thead><tr><th scope="col">Team</th><th scope="col">Members</th><th scope="col">Projects</th><th scope="col">Your role</th><th scope="col" className="cell-chevron"><span className="sr-only">Open</span></th></tr></thead>
              <tbody>
                {visible.map((team) => (
                  <tr key={team.id} onClick={() => navigate(href.team(team.id))}>
                    <td>
                      <a className="member" href={href.team(team.id)} onClick={(event) => event.stopPropagation()}>
                        <span className="tenant-card__mark" aria-hidden="true">{team.name.charAt(0).toUpperCase()}</span>
                        <span className="member__text"><strong>{team.name}</strong><small>{team.description ?? team.slug}</small></span>
                      </a>
                    </td>
                    <td className="muted">{team.member_count}</td>
                    <td className="muted">{team.project_count}</td>
                    <td>{team.my_team_role ? <span className="pill pill--brand">{TEAM_ROLE_LABELS[team.my_team_role]}</span> : <span className="muted">—</span>}</td>
                    <td className="cell-chevron"><ChevronRight aria-hidden="true" /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
      {creating && (
        <NewTeamDialog
          context={context}
          onClose={() => setCreating(false)}
          onCreated={(team) => { setCreating(false); navigate(href.team(team.id)) }}
        />
      )}
    </>
  )
}

function NewTeamDialog({ context, onClose, onCreated }: { context: TenantContext; onClose: () => void; onCreated: (team: Team) => void }) {
  const [name, setName] = useState('')
  const [slug, setSlug] = useState('')
  const [slugEdited, setSlugEdited] = useState(false)
  const [description, setDescription] = useState('')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function submit(event: FormEvent) {
    event.preventDefault()
    setSaving(true)
    setError(null)
    try {
      onCreated(await createTeam(context, { name: name.trim(), slug: slug.trim(), description: description.trim() || null }))
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'The team could not be created.')
      setSaving(false)
    }
  }

  return (
    <Modal
      title="New team"
      description="A team owns projects. Add its members next, then assign it projects from Services."
      onClose={onClose}
      footer={<>
        <button type="button" className="button button--secondary" onClick={onClose}>Cancel</button>
        <button type="submit" form="new-team-form" className="button button--primary" disabled={saving}>{saving ? <LoaderCircle className="spin" /> : <Plus />} {saving ? 'Creating…' : 'Create team'}</button>
      </>}
    >
      <form id="new-team-form" className="form-stack" onSubmit={(event) => void submit(event)}>
        {error && <p className="inline-alert inline-alert--danger" role="alert"><XCircle aria-hidden="true" />{error}</p>}
        <div className="field-row">
          <div className="field"><label htmlFor="team-name">Team name</label><input id="team-name" value={name} onChange={(event) => { setName(event.target.value); if (!slugEdited) setSlug(toSlug(event.target.value)) }} minLength={2} maxLength={120} required /></div>
          <div className="field">
            <label htmlFor="team-slug">Short name</label>
            <input id="team-slug" value={slug} onChange={(event) => { setSlug(event.target.value); setSlugEdited(true) }} pattern="[a-z0-9][a-z0-9\-]{1,62}" title="Lowercase letters, numbers and hyphens" aria-describedby="team-slug-hint" required />
          </div>
        </div>
        <small id="team-slug-hint" className="field__hint">Used in the team's Kubernetes namespace, for example vd-{context.slug ?? 'org'}-{slug || 'payments'}.</small>
        <div className="field"><label htmlFor="team-description">Description <span className="muted">(optional)</span></label><input id="team-description" value={description} onChange={(event) => setDescription(event.target.value)} maxLength={500} /></div>
      </form>
    </Modal>
  )
}

export function TeamDetailPage({ context, id, onUnauthorized }: { context: TenantContext; id: string; onUnauthorized: () => void }) {
  const [team, setTeam] = useState<TeamDetail | null>(null)
  const [error, setError] = useState<{ message: string; missing: boolean } | null>(null)
  const [adding, setAdding] = useState(false)
  const [registering, setRegistering] = useState(false)
  const [serviceNotice, setServiceNotice] = useState<string | null>(null)
  const [removing, setRemoving] = useState<TeamMember | null>(null)
  const [memberError, setMemberError] = useState<string | null>(null)

  const load = useCallback(async () => {
    setError(null)
    try {
      setTeam(await getTeam(context, id))
    } catch (reason) {
      if (reason instanceof ApiError && reason.status === 401) return onUnauthorized()
      setError({ message: reason instanceof ApiError ? reason.message : 'The team could not be loaded.', missing: reason instanceof ApiError && reason.status === 404 })
    }
  }, [context, id, onUnauthorized])

  useEffect(() => {
    // A different team ID resets to the loading state rather than showing the previous team.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setTeam(null)
    void load()
  }, [load])

  if (error) {
    return (
      <>
        <PageHeader title="Team" />
        <Card>
          {error.missing
            ? <EmptyState icon={<UsersRound />} title="Team not found" action={<a className="button button--secondary" href={href.teams}>Back to teams</a>}>It may belong to another organization or have been removed.</EmptyState>
            : <p className="inline-alert inline-alert--danger" role="alert"><XCircle aria-hidden="true" />{error.message} <button className="text-button" onClick={() => void load()}>Retry</button></p>}
        </Card>
      </>
    )
  }
  if (team === null) return <><PageHeader title="Team" /><Card><SkeletonRows rows={5} label="Loading team" /></Card></>

  const manage = canManageTeamMembers(context.role, team)
  // Admins register for any team; developers only for teams they belong to.
  const canRegister = canDeploy(context.role) && (context.role !== 'developer' || team.my_team_role !== null)
  const rows = serviceRows(team.projects)
  const latest = rows.flatMap((row) => (row.workload?.latest_release ? [row.workload.latest_release.state] : []))

  async function changeRole(member: TeamMember, teamRole: TeamRole) {
    setMemberError(null)
    try {
      const members = await updateTeamMember(context, id, member.user_id, teamRole)
      setTeam((current) => (current ? { ...current, members } : current))
    } catch (reason) {
      setMemberError(reason instanceof ApiError ? reason.message : 'The team role could not be changed.')
    }
  }

  return (
    <>
      <PageHeader
        title={team.name}
        description={team.description ?? `Services owned by ${team.name} and the people who can ship them.`}
        meta={<>
          <code className="code-chip">{team.slug}</code>
          <span className="meta-item">Namespace <code className="code-chip">vd-{context.slug ?? 'org'}-{team.slug}</code></span>
          {team.my_team_role && <span className="pill pill--brand">You are a {TEAM_ROLE_LABELS[team.my_team_role].toLowerCase()}</span>}
        </>}
      />
      <section className="kpi-grid" aria-label="Team summary">
        <Kpi label="Services" value={rows.filter((row) => row.workload).length} detail={`${team.project_count} project${team.project_count === 1 ? '' : 's'}`} icon={<Boxes />} tone="neutral" />
        <Kpi label="Members" value={team.member_count} detail="Can release and deploy" icon={<Users />} tone="neutral" />
        <Kpi label="Approved" value={latest.filter((state) => state === 'approved').length} detail="Latest release approved" icon={<ShieldCheck />} tone="success" />
        <Kpi label="Blocked" value={latest.filter((state) => state === 'blocked').length} detail="Latest release blocked" icon={<ShieldX />} tone="danger" />
      </section>

      <Card
        id="team-services"
        title="Services"
        description="Latest release decision for each service this team owns."
        flush
        actions={canRegister ? <button type="button" className="button button--primary" onClick={() => setRegistering(true)}><Plus /> Register service</button> : undefined}
      >
        {serviceNotice && <p className="inline-alert inline-alert--success card__notice" role="status"><CheckCircle2 aria-hidden="true" />{serviceNotice}</p>}
        {rows.length === 0
          ? <div className="card__body"><EmptyState icon={<UsersRound />} title="No projects yet">{canManageTeams(context.role) ? <>Assign projects to this team from <a href={href.services}>Services</a>.</> : 'An admin can assign projects to this team.'}</EmptyState></div>
          : <ServiceTable rows={rows} caption={`${team.name} services`} showOwner={false} />}
      </Card>

      <Card
        id="team-members"
        title="Members"
        description={manage ? 'Members can release and deploy this team’s services. Maintainers can also manage members.' : 'Only admins and this team’s maintainers can change members.'}
        flush
        actions={manage ? <button type="button" className="button button--primary" onClick={() => setAdding(true)}><UserPlus /> Add member</button> : undefined}
      >
        {memberError && <p className="inline-alert inline-alert--danger card__notice" role="alert"><XCircle aria-hidden="true" />{memberError}</p>}
        {team.members.length === 0 ? (
          <div className="card__body"><EmptyState icon={<Users />} title="No members yet">{manage ? 'Add the people who ship this team’s services.' : 'Nobody has been added to this team yet.'}</EmptyState></div>
        ) : (
          <div className="table-wrap">
            <table className="data-table" aria-label={`${team.name} members`}>
              <thead><tr><th scope="col">Member</th><th scope="col">Team role</th><th scope="col" className="hide-sm">Organization role</th><th scope="col" className="hide-sm">Added</th>{manage && <th scope="col"><span className="sr-only">Actions</span></th>}</tr></thead>
              <tbody>
                {team.members.map((member) => (
                  <tr key={member.user_id}>
                    <td>
                      <span className="member">
                        <span className="avatar" aria-hidden="true">{initials(member.display_name)}</span>
                        <span className="member__text"><strong>{member.display_name}{member.email === context.actor ? ' (you)' : ''}</strong><small>{member.email}</small></span>
                      </span>
                      {!member.is_active && <span className="pill pill--danger member-flag">Deactivated</span>}
                    </td>
                    <td>
                      {manage ? (
                        <Select value={member.team_role} onChange={(value) => void changeRole(member, value as TeamRole)} label={`Team role for ${member.display_name}`} className="select--sm">
                          {TEAM_ROLES.map((option) => <option key={option.role} value={option.role}>{TEAM_ROLE_LABELS[option.role]}</option>)}
                        </Select>
                      ) : (
                        <span className={`pill ${member.team_role === 'maintainer' ? 'pill--brand' : 'pill--neutral'}`}>{TEAM_ROLE_LABELS[member.team_role]}</span>
                      )}
                    </td>
                    <td className="hide-sm muted">{ROLE_LABELS[member.role]}</td>
                    <td className="hide-sm muted nowrap"><Timestamp value={member.added_at} /></td>
                    {manage && (
                      <td className="cell-actions">
                        <button type="button" className="icon-button icon-button--sm" onClick={() => setRemoving(member)} aria-label={`Remove ${member.display_name} from ${team.name}`}><UserMinus /></button>
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {registering && (
        <RegisterServiceDialog
          context={context}
          teams={[team]}
          defaultTeamId={team.id}
          onClose={() => setRegistering(false)}
          onRegistered={(service) => {
            setRegistering(false)
            setServiceNotice(registeredNotice(service))
            void load()
          }}
        />
      )}
      {adding && (
        <AddTeamMemberDialog
          context={context}
          team={team}
          onClose={() => setAdding(false)}
          onAdded={(members) => {
            setAdding(false)
            setTeam((current) => (current ? { ...current, members, member_count: members.length } : current))
          }}
        />
      )}
      {removing && (
        <ConfirmDialog
          title={`Remove ${removing.display_name} from ${team.name}?`}
          consequences={[
            `${removing.display_name} will no longer be able to release or deploy ${team.name}'s services.`,
            'Their organization account, other teams and past audit history are not affected.',
            'You can add them back at any time.',
          ]}
          confirmLabel="Remove from team"
          onClose={() => setRemoving(null)}
          onConfirm={async () => {
            await removeTeamMember(context, id, removing.user_id)
            setRemoving(null)
            setTeam((current) => {
              if (!current) return current
              const members = current.members.filter((item) => item.user_id !== removing.user_id)
              return { ...current, members, member_count: members.length }
            })
          }}
        />
      )}
    </>
  )
}

function AddTeamMemberDialog({ context, team, onClose, onAdded }: { context: TenantContext; team: TeamDetail; onClose: () => void; onAdded: (members: TeamMember[]) => void }) {
  const [directory, setDirectory] = useState<DirectoryUser[] | null>(null)
  const [userId, setUserId] = useState('')
  const [teamRole, setTeamRole] = useState<TeamRole>('member')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    listDirectory(context)
      .then((users) => {
        const current = new Set(team.members.map((member) => member.user_id))
        const candidates = users.filter((user) => user.is_active && !current.has(user.id))
        setDirectory(candidates)
        setUserId(candidates[0]?.id ?? '')
      })
      .catch((reason) => setError(reason instanceof ApiError ? reason.message : 'Members could not be loaded.'))
  }, [context, team.members])

  async function submit(event: FormEvent) {
    event.preventDefault()
    setSaving(true)
    setError(null)
    try {
      onAdded(await addTeamMember(context, team.id, userId, teamRole))
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'The member could not be added.')
      setSaving(false)
    }
  }

  return (
    <Modal
      title={`Add a member to ${team.name}`}
      description="Choose someone who already has an account in this organization."
      onClose={onClose}
      footer={<>
        <button type="button" className="button button--secondary" onClick={onClose}>Cancel</button>
        <button type="submit" form="add-team-member-form" className="button button--primary" disabled={saving || !userId}>{saving ? <LoaderCircle className="spin" /> : <UserPlus />} {saving ? 'Adding…' : 'Add to team'}</button>
      </>}
    >
      <form id="add-team-member-form" className="form-stack" onSubmit={(event) => void submit(event)}>
        {error && <p className="inline-alert inline-alert--danger" role="alert"><XCircle aria-hidden="true" />{error}</p>}
        {directory === null && !error ? (
          <SkeletonRows rows={2} label="Loading members" />
        ) : directory && directory.length === 0 ? (
          <p className="inline-alert inline-alert--info" role="note">Everyone in this organization is already on this team. Admins can add new people from Members.</p>
        ) : directory ? (
          <>
            <div className="field">
              <label htmlFor="team-member-user">Person</label>
              <Select id="team-member-user" value={userId} onChange={setUserId}>
                {directory.map((user) => <option key={user.id} value={user.id}>{user.display_name} — {user.email} ({ROLE_LABELS[user.role]})</option>)}
              </Select>
            </div>
            <RadioCards
              name="team-role"
              legend="Team role"
              value={teamRole}
              onChange={setTeamRole}
              options={TEAM_ROLES.map((option) => ({ value: option.role, label: TEAM_ROLE_LABELS[option.role], description: option.summary }))}
            />
            {directory.find((user) => user.id === userId)?.role === 'viewer' && (
              <p className="field__hint field__hint--warning">Viewers can join a team, but their organization role still prevents them from changing anything.</p>
            )}
          </>
        ) : null}
      </form>
    </Modal>
  )
}

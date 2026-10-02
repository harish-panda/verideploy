import { Boxes, CheckCircle2, LoaderCircle, Plus, Search, ShieldAlert, XCircle } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import { ApiError, listCatalog, listTeams, setProjectOwner } from '../api'
import { serviceRows } from '../catalog'
import { ServiceTable } from '../components/Catalog'
import { RegisterServiceDialog } from '../components/RegisterServiceDialog'
import type { RegisteredService } from '../serviceProfile'
import { EmptyState, Modal, PageHeader, Select, SkeletonRows, Tabs } from '../components/ui'
import { canDeploy, canManageTeams } from '../roles'
import { registeredNotice } from '../serviceProfile'
import type { CatalogProject, Team, TenantContext } from '../types'

type OwnerFilter = 'all' | 'mine' | 'shared'

export function ServicesPage({ context, onUnauthorized }: { context: TenantContext; onUnauthorized: () => void }) {
  const [projects, setProjects] = useState<CatalogProject[] | null>(null)
  const [teams, setTeams] = useState<Team[]>([])
  const [error, setError] = useState<string | null>(null)
  const [filter, setFilter] = useState<OwnerFilter>('all')
  const [team, setTeam] = useState('')
  const [query, setQuery] = useState('')
  const [editing, setEditing] = useState<CatalogProject | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [registering, setRegistering] = useState(false)

  const load = useCallback(async () => {
    setError(null)
    try {
      const [nextProjects, nextTeams] = await Promise.all([listCatalog(context), listTeams(context)])
      setProjects(nextProjects)
      setTeams(nextTeams)
    } catch (reason) {
      if (reason instanceof ApiError && reason.status === 401) return onUnauthorized()
      setError(reason instanceof ApiError ? reason.message : 'Services could not be loaded.')
    }
  }, [context, onUnauthorized])

  useEffect(() => {
    // Fetching server state is the intended external synchronization for this page.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void load()
  }, [load])

  const myTeams = new Set(teams.filter((item) => item.my_team_role !== null).map((item) => item.id))
  const all = projects ?? []
  const matches = (project: CatalogProject, value: OwnerFilter) =>
    value === 'all' || (value === 'shared' ? project.team_id === null : project.team_id !== null && myTeams.has(project.team_id))
  const needle = query.trim().toLowerCase()
  const visible = all
    .filter((project) => matches(project, filter))
    .filter((project) => !team || project.team_id === team)
    .filter((project) => !needle || [project.name, project.slug, project.team_name ?? '', ...project.workloads.map((item) => item.name)].some((value) => value.toLowerCase().includes(needle)))
  const rows = serviceRows(visible)
  const count = (value: OwnerFilter) => serviceRows(all.filter((project) => matches(project, value))).length

  return (
    <>
      <PageHeader
        title="Services"
        description={`Every service in ${context.name}, the team that owns it and its latest release decision. Only a service's own team can release or deploy it.`}
        actions={canDeploy(context.role) ? <button type="button" className="button button--primary" onClick={() => setRegistering(true)}><Plus /> Register service</button> : undefined}
      />
      <section className="card card--flush card--fill" aria-label="Service catalog">
        <div className="card__tabs">
          <Tabs<OwnerFilter>
            label="Filter by owner"
            value={filter}
            onChange={setFilter}
            items={[
              { value: 'all', label: 'All', count: count('all') },
              { value: 'mine', label: 'My teams', count: count('mine') },
              { value: 'shared', label: 'Shared', count: count('shared'), tone: 'warning' },
            ]}
          />
        </div>
        <div className="card__toolbar card__toolbar--split">
          <label className="search">
            <Search aria-hidden="true" />
            <span className="sr-only">Search services</span>
            <input type="search" placeholder="Search service, project or team" value={query} onChange={(event) => setQuery(event.target.value)} />
          </label>
          <Select value={team} onChange={setTeam} label="Filter by team" className="select--sm">
            <option value="">All teams</option>
            {teams.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
          </Select>
        </div>
        {notice && <p className="inline-alert inline-alert--success card__notice" role="status"><CheckCircle2 aria-hidden="true" />{notice}</p>}
        {error ? (
          <div className="card__body"><p className="inline-alert inline-alert--danger" role="alert"><XCircle aria-hidden="true" />{error} <button className="text-button" onClick={() => void load()}>Retry</button></p></div>
        ) : projects === null ? (
          <div className="card__body"><SkeletonRows rows={5} label="Loading services" /></div>
        ) : all.length === 0 ? (
          <div className="card__body"><EmptyState icon={<Boxes />} title="No services yet" action={canDeploy(context.role) ? <button type="button" className="button button--primary" onClick={() => setRegistering(true)}><Plus /> Register service</button> : undefined}>Register a service so its team can release it, or run a demo release.</EmptyState></div>
        ) : rows.length === 0 ? (
          <div className="card__body"><EmptyState icon={<Search />} title="No matching services">Try another owner, team or search term.</EmptyState></div>
        ) : (
          <ServiceTable rows={rows} caption="Services" onChangeOwner={canManageTeams(context.role) ? setEditing : undefined} />
        )}
      </section>
      {registering && (
        <RegisterServiceDialog
          context={context}
          teams={teams}
          onClose={() => setRegistering(false)}
          onRegistered={(service: RegisteredService) => {
            setRegistering(false)
            setNotice(registeredNotice(service))
            void load()
          }}
        />
      )}
      {editing && (
        <OwnerDialog
          context={context}
          project={editing}
          teams={teams}
          onClose={() => setEditing(null)}
          onSaved={(message) => {
            setEditing(null)
            setNotice(message)
            void load()
          }}
        />
      )}
    </>
  )
}

function OwnerDialog({ context, project, teams, onClose, onSaved }: { context: TenantContext; project: CatalogProject; teams: Team[]; onClose: () => void; onSaved: (message: string) => void }) {
  const [teamId, setTeamId] = useState(project.team_id ?? '')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const next = teams.find((item) => item.id === teamId)
  const services = project.workloads.length
  const serviceText = `${services} service${services === 1 ? '' : 's'}`

  async function save() {
    setSaving(true)
    setError(null)
    try {
      await setProjectOwner(context, project.id, teamId || null)
      onSaved(next ? `${project.name} now belongs to ${next.name}.` : `${project.name} is now shared by the organization.`)
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'The owner could not be changed.')
      setSaving(false)
    }
  }

  return (
    <Modal
      title={`Change owner of ${project.name}`}
      description={`The owner applies to the whole project and its ${serviceText}.`}
      onClose={onClose}
      footer={<>
        <button type="button" className="button button--secondary" onClick={onClose}>Cancel</button>
        <button type="button" className="button button--primary" disabled={saving || teamId === (project.team_id ?? '')} onClick={() => void save()}>{saving ? <LoaderCircle className="spin" /> : null}Save owner</button>
      </>}
    >
      <div className="form-stack">
        {error && <p className="inline-alert inline-alert--danger" role="alert"><XCircle aria-hidden="true" />{error}</p>}
        <div className="field">
          <label htmlFor="owner-team">Owning team</label>
          <Select id="owner-team" value={teamId} onChange={setTeamId}>
            <option value="">Shared — no owning team</option>
            {teams.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
          </Select>
        </div>
        <p className="inline-alert inline-alert--info" role="note">
          <ShieldAlert aria-hidden="true" />
          {next
            ? `Only members of ${next.name} will be able to release or deploy these services. Admins, approvers and CI keep their access.`
            : 'Any developer can change shared services, unless your organization requires team ownership in Settings.'}
        </p>
      </div>
    </Modal>
  )
}

import { Building2, CheckCircle2, LoaderCircle, Pause, Play, Plus, Search, XCircle } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { ApiError, createOrganization, listOrganizations, setOrganizationStatus } from '../api'
import { ConfirmDialog, EmptyState, Modal, PageHeader, SkeletonRows, Timestamp } from '../components/ui'
import type { Organization, TenantContext } from '../types'

function toSlug(name: string) {
  return name.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 63)
}

export function OrganizationsPage({ context }: { context: TenantContext }) {
  const [organizations, setOrganizations] = useState<Organization[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [creating, setCreating] = useState(false)
  const [created, setCreated] = useState<string | null>(null)
  const [query, setQuery] = useState('')
  const [toggling, setToggling] = useState<Organization | null>(null)

  const load = useCallback(async () => {
    setError(null)
    try {
      setOrganizations(await listOrganizations(context))
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'Organizations could not be loaded.')
    }
  }, [context])

  useEffect(() => {
    // Fetching server state is the intended external synchronization for this page.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void load()
  }, [load])

  const needle = query.trim().toLowerCase()
  const visible = (organizations ?? []).filter((organization) => !needle || organization.name.toLowerCase().includes(needle) || organization.slug.includes(needle))

  return (
    <>
      <PageHeader
        title="Organizations"
        description="Every organization on this platform. Each has its own members, releases and audit log, and only super admins can create them."
        actions={<button type="button" className="button button--primary" onClick={() => { setCreated(null); setCreating(true) }}><Plus /> New organization</button>}
      />
      <section className="card card--flush card--fill" aria-label="Organizations">
        <div className="card__toolbar card__toolbar--split">
          <label className="search">
            <Search aria-hidden="true" />
            <span className="sr-only">Search organizations</span>
            <input type="search" placeholder="Search name or short name" value={query} onChange={(event) => setQuery(event.target.value)} />
          </label>
          <span className="muted small">{organizations ? `${visible.length} of ${organizations.length} organizations` : ''}</span>
        </div>
        {created && <p className="inline-alert inline-alert--success card__notice" role="status"><CheckCircle2 aria-hidden="true" />{created}</p>}
        {error ? (
          <div className="card__body"><p className="inline-alert inline-alert--danger" role="alert"><XCircle aria-hidden="true" />{error} <button className="text-button" onClick={() => void load()}>Retry</button></p></div>
        ) : organizations === null ? (
          <div className="card__body"><SkeletonRows rows={3} label="Loading organizations" /></div>
        ) : organizations.length === 0 ? (
          <div className="card__body"><EmptyState icon={<Building2 />} title="No organizations yet">Create one to invite its first admin.</EmptyState></div>
        ) : visible.length === 0 ? (
          <div className="card__body"><EmptyState icon={<Search />} title="No matching organizations">Try another name.</EmptyState></div>
        ) : (
          <div className="table-wrap">
            <table className="data-table" aria-label="Organizations">
              <thead><tr><th scope="col">Organization</th><th scope="col">Short name</th><th scope="col">Status</th><th scope="col" className="hide-sm">Created</th><th scope="col"><span className="sr-only">Actions</span></th></tr></thead>
              <tbody>
                {visible.map((organization) => (
                  <tr key={organization.id} className={organization.status === 'suspended' ? 'row--muted' : undefined}>
                    <td>
                      <span className="member">
                        <span className="tenant-card__mark" aria-hidden="true">{organization.name.charAt(0).toUpperCase()}</span>
                        <span className="member__text"><strong>{organization.name}{organization.id === context.id ? ' (yours)' : ''}</strong><small title={organization.id}>{organization.id.slice(0, 8)}</small></span>
                      </span>
                    </td>
                    <td><code className="code-chip">{organization.slug}</code></td>
                    <td>{organization.status === 'suspended' ? <span className="pill pill--danger">Suspended</span> : <span className="pill pill--success">Active</span>}</td>
                    <td className="muted nowrap hide-sm"><Timestamp value={organization.created_at} /></td>
                    <td className="cell-actions">
                      {organization.id !== context.id && (
                        <button type="button" className="button button--ghost button--sm" onClick={() => { setCreated(null); setToggling(organization) }}>
                          {organization.status === 'suspended' ? <><Play /> Reactivate</> : <><Pause /> Suspend</>}
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
      {toggling && (
        <ConfirmDialog
          title={toggling.status === 'suspended' ? `Reactivate ${toggling.name}?` : `Suspend ${toggling.name}?`}
          consequences={toggling.status === 'suspended' ? [
            'Its members can sign in again, and CI can submit releases again.',
            'Nothing was deleted while it was suspended.',
          ] : [
            'Every member is signed out at once and cannot sign in.',
            'Every API call for this organization, including CI, is refused.',
            'Its releases, evidence and audit log are kept, and you can reactivate it later.',
          ]}
          confirmLabel={toggling.status === 'suspended' ? 'Reactivate organization' : 'Suspend organization'}
          tone={toggling.status === 'suspended' ? 'primary' : 'danger'}
          onClose={() => setToggling(null)}
          onConfirm={async () => {
            const updated = await setOrganizationStatus(context, toggling.id, toggling.status === 'suspended' ? 'active' : 'suspended')
            setToggling(null)
            setOrganizations((current) => (current ?? []).map((item) => (item.id === updated.id ? updated : item)))
            setCreated(updated.status === 'suspended' ? `${updated.name} is suspended.` : `${updated.name} is active again.`)
          }}
        />
      )}
      {creating && (
        <NewOrganizationDialog
          context={context}
          onClose={() => setCreating(false)}
          onCreated={(organization, adminEmail) => {
            setOrganizations((current) => [...(current ?? []), organization])
            setCreated(`${organization.name} is ready. ${adminEmail} can sign in with the organization name "${organization.slug}".`)
            setCreating(false)
          }}
        />
      )}
    </>
  )
}

function NewOrganizationDialog({ context, onClose, onCreated }: { context: TenantContext; onClose: () => void; onCreated: (organization: Organization, adminEmail: string) => void }) {
  const [name, setName] = useState('')
  const [slug, setSlug] = useState('')
  const [slugEdited, setSlugEdited] = useState(false)
  const [adminName, setAdminName] = useState('')
  const [adminEmail, setAdminEmail] = useState('')
  const [adminPassword, setAdminPassword] = useState('')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function submit(event: FormEvent) {
    event.preventDefault()
    setSaving(true)
    setError(null)
    try {
      const organization = await createOrganization(context, { name: name.trim(), slug: slug.trim(), adminName: adminName.trim(), adminEmail: adminEmail.trim(), adminPassword })
      onCreated(organization, adminEmail.trim().toLowerCase())
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'The organization could not be created.')
      setSaving(false)
    }
  }

  return (
    <Modal
      title="New organization"
      description="Creates an isolated organization and its first admin, who can then add their own team."
      onClose={onClose}
      footer={<>
        <button type="button" className="button button--secondary" onClick={onClose}>Cancel</button>
        <button type="submit" form="new-organization-form" className="button button--primary" disabled={saving}>{saving ? <LoaderCircle className="spin" /> : <Plus />} {saving ? 'Creating…' : 'Create organization'}</button>
      </>}
    >
      <form id="new-organization-form" className="form-stack" onSubmit={(event) => void submit(event)}>
        {error && <p className="inline-alert inline-alert--danger" role="alert"><XCircle aria-hidden="true" />{error}</p>}
        <div className="field-row">
          <div className="field"><label htmlFor="org-name">Organization name</label><input id="org-name" value={name} onChange={(event) => { setName(event.target.value); if (!slugEdited) setSlug(toSlug(event.target.value)) }} minLength={2} maxLength={120} required /></div>
          <div className="field">
            <label htmlFor="org-slug">Short name</label>
            <input id="org-slug" value={slug} onChange={(event) => { setSlug(event.target.value); setSlugEdited(true) }} pattern="[a-z0-9][a-z0-9\-]{1,62}" title="Lowercase letters, numbers and hyphens" aria-describedby="org-slug-hint" required />
          </div>
        </div>
        <small id="org-slug-hint" className="field__hint">Members type the short name when they sign in. It cannot be changed later.</small>
        <p className="form-section">First admin</p>
        <div className="field"><label htmlFor="admin-name">Name</label><input id="admin-name" value={adminName} onChange={(event) => setAdminName(event.target.value)} required /></div>
        <div className="field"><label htmlFor="admin-email">Email</label><input id="admin-email" type="email" autoComplete="off" value={adminEmail} onChange={(event) => setAdminEmail(event.target.value)} maxLength={120} required /></div>
        <div className="field">
          <label htmlFor="admin-password">Initial password</label>
          <input id="admin-password" type="password" autoComplete="new-password" aria-describedby="admin-password-hint" value={adminPassword} onChange={(event) => setAdminPassword(event.target.value)} minLength={12} maxLength={128} required />
          <small id="admin-password-hint" className="field__hint">At least 12 characters. Share it privately; they can change it in Settings.</small>
        </div>
      </form>
    </Modal>
  )
}

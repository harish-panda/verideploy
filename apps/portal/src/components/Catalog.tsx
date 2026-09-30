import { Bot, Boxes, Plug, UsersRound } from 'lucide-react'
import type { ServiceRow } from '../catalog'
import { href } from '../router'
import type { CatalogProject, CatalogWorkload } from '../types'
import { StatusBadge } from './StatusBadge'
import { Timestamp } from './ui'

const TYPE_LABELS: Record<CatalogWorkload['workload_type'], string> = {
  application: 'Application',
  ai_agent: 'AI agent',
  mcp_server: 'MCP server',
}

export function WorkloadTypePill({ type }: { type: CatalogWorkload['workload_type'] }) {
  const tone = type === 'ai_agent' ? 'pill--agent' : type === 'mcp_server' ? 'pill--mcp' : 'pill--neutral'
  const Icon = type === 'ai_agent' ? Bot : type === 'mcp_server' ? Plug : Boxes
  return <span className={`pill ${tone}`}><Icon aria-hidden="true" />{TYPE_LABELS[type]}</span>
}

export function OwnerLabel({ project }: { project: Pick<CatalogProject, 'team_id' | 'team_name'> }) {
  if (!project.team_id) return <span className="pill pill--neutral" title="Not owned by a team">Shared</span>
  return <a className="cell-with-icon owner-link" href={href.team(project.team_id)}><UsersRound aria-hidden="true" />{project.team_name}</a>
}

export function ServiceTable({ rows, caption, showOwner = true, onChangeOwner }: { rows: ServiceRow[]; caption: string; showOwner?: boolean; onChangeOwner?: (project: CatalogProject) => void }) {
  return (
    <div className="table-wrap">
      <table className="data-table" aria-label={caption}>
        <thead>
          <tr>
            <th scope="col">Service</th>
            <th scope="col" className="hide-sm">Project</th>
            {showOwner && <th scope="col">Owner</th>}
            <th scope="col">Latest release</th>
            <th scope="col" className="hide-sm">Releases</th>
            {onChangeOwner && <th scope="col"><span className="sr-only">Actions</span></th>}
          </tr>
        </thead>
        <tbody>
          {rows.map(({ project, workload }) => (
            <tr key={workload?.id ?? project.id}>
              <td>
                {workload ? (
                  <span className="service-cell"><strong>{workload.name}</strong><WorkloadTypePill type={workload.workload_type} /></span>
                ) : (
                  <span className="muted">No services registered yet</span>
                )}
              </td>
              <td className="hide-sm"><span className="cell-sub-block"><span>{project.name}</span><small className="cell-sub mono">{project.slug}</small></span></td>
              {showOwner && <td><OwnerLabel project={project} /></td>}
              <td>
                {workload?.latest_release ? (
                  <a className="release-link" href={href.release(workload.latest_release.id)} aria-label={`Open latest release of ${workload.name}`}>
                    <StatusBadge state={workload.latest_release.state} />
                    <small className="muted"><Timestamp value={workload.latest_release.created_at} /></small>
                  </a>
                ) : (
                  <span className="muted">{workload ? 'No releases yet' : '—'}</span>
                )}
              </td>
              <td className="hide-sm muted">{workload?.release_count ?? 0}</td>
              {onChangeOwner && (
                <td className="cell-actions">
                  <button type="button" className="button button--ghost button--sm" onClick={() => onChangeOwner(project)} aria-label={`Change owner of project ${project.name}`}>Change owner</button>
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

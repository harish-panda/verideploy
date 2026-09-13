import { BadgeCheck, CheckCircle2, Clock3, Database, FileKey2, GitBranch, PackageSearch, ScanSearch } from 'lucide-react'
import type { Evidence } from '../types'

const names: Record<string, string> = {
  sbom: 'Software bill of materials',
  vulnerability_scan: 'Vulnerability scan',
  secret_scan: 'Secret scan',
  signature: 'Artifact signature',
  provenance: 'Build provenance',
}

const icons = { sbom: PackageSearch, vulnerability_scan: ScanSearch, secret_scan: FileKey2, signature: CheckCircle2, provenance: GitBranch }

export function EvidenceGrid({ evidence }: { evidence: Evidence[] }) {
  return (
    <section className="panel" aria-labelledby="evidence-title">
      <div className="panel-heading">
        <div>
          <p className="eyebrow">Evidence snapshot</p>
          <h2 id="evidence-title">{evidence.length} security signals collected</h2>
        </div>
      </div>
      {evidence.length === 0 ? (
        <p className="empty-copy">No evidence has been attached to this release.</p>
      ) : (
        <div className="evidence-grid">
          {evidence.map((item) => {
            const Icon = icons[item.kind as keyof typeof icons] ?? Database
            return (
              <article className="evidence-card" key={item.id}>
                <div className="evidence-icon"><Icon size={20} aria-hidden="true" /></div>
                <div>
                  <strong>{names[item.kind] ?? item.kind}</strong>
                  <span className={`signal signal--${item.status}`}>{item.status}</span>
                  <p className="evidence-meta">{item.source}{item.tool_version ? ` ${item.tool_version}` : ''}</p>
                  {item.integrity_verified && (
                    <span className="integrity-chip"><BadgeCheck size={13} aria-hidden="true" /> Artifact bound</span>
                  )}
                  <small><Clock3 size={13} aria-hidden="true" /> {new Date(item.observed_at).toLocaleString()}</small>
                </div>
              </article>
            )
          })}
        </div>
      )}
    </section>
  )
}

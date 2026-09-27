import { BadgeCheck, CheckCircle2, CircleAlert, Database, FileKey2, GitBranch, PackageSearch, ScanSearch, XCircle } from 'lucide-react'
import type { Evidence } from '../types'
import { EmptyState, Timestamp } from './ui'

const names: Record<string, string> = {
  sbom: 'Dependency list (SBOM)',
  vulnerability_scan: 'Vulnerability scan',
  secret_scan: 'Secret scan',
  signature: 'Image signature',
  provenance: 'Build provenance',
}

const icons = { sbom: PackageSearch, vulnerability_scan: ScanSearch, secret_scan: FileKey2, signature: CheckCircle2, provenance: GitBranch }

const statusIcons = { pass: CheckCircle2, fail: XCircle, unavailable: CircleAlert }

export function EvidenceGrid({ evidence }: { evidence: Evidence[] }) {
  return (
    <section className="card card--flush" aria-labelledby="evidence-title">
      <div className="card__header">
        <div>
          <h2 id="evidence-title">Security scans</h2>
          <p>{evidence.length} scan result{evidence.length === 1 ? '' : 's'} for this exact image</p>
        </div>
      </div>
      {evidence.length === 0 ? (
        <div className="card__body">
          <EmptyState icon={<Database />} title="No scan results yet">
            Upload dependency, vulnerability, secret, signature and provenance results to check this release.
          </EmptyState>
        </div>
      ) : (
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr><th scope="col">Scan</th><th scope="col">Result</th><th scope="col">Tool</th><th scope="col">Image match</th></tr>
            </thead>
            <tbody>
              {evidence.map((item) => {
                const Icon = icons[item.kind as keyof typeof icons] ?? Database
                const StatusIcon = statusIcons[item.status]
                return (
                  <tr key={item.id}>
                    <td className="nowrap"><span className="cell-with-icon"><span className="cell-icon"><Icon aria-hidden="true" /></span><strong>{names[item.kind] ?? item.kind}</strong></span></td>
                    <td><span className={`signal signal--${item.status}`}><StatusIcon aria-hidden="true" />{item.status}</span></td>
                    <td className="nowrap"><span className="tool">{item.source}</span><small className="cell-sub">{item.tool_version && <>v{item.tool_version} · </>}<Timestamp value={item.observed_at} /></small></td>
                    <td>{item.integrity_verified ? <span className="integrity-chip"><BadgeCheck aria-hidden="true" /> Verified</span> : <span className="muted">Not checked</span>}</td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}

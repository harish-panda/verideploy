import { AlertTriangle, CheckCircle2, CircleDashed, Download, Info, ShieldCheck, XCircle } from 'lucide-react'
import { useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import { ApiError, getComplianceReport, listTeams } from '../api'
import { Card, EmptyState, PageHeader, Select, SkeletonRows, Tabs } from '../components/ui'
import { href } from '../router'
import type { ComplianceFramework, ComplianceReport, ControlStatus, Team, TenantContext } from '../types'

const FRAMEWORKS: { value: ComplianceFramework; label: string }[] = [
  { value: 'nist-ssdf', label: 'NIST SSDF' },
  { value: 'soc2', label: 'SOC 2' },
  { value: 'eu-cra', label: 'EU CRA' },
]

const STATUS: Record<ControlStatus, { label: string; tone: string; icon: ReactNode; detail: string }> = {
  met: { label: 'Met', tone: 'success', icon: <CheckCircle2 aria-hidden="true" />, detail: 'Every mapped rule passed' },
  at_risk: { label: 'At risk', tone: 'warning', icon: <AlertTriangle aria-hidden="true" />, detail: 'A mapped rule warned' },
  failing: { label: 'Failing', tone: 'danger', icon: <XCircle aria-hidden="true" />, detail: 'A mapped rule failed' },
  no_evidence: { label: 'No evidence', tone: 'neutral', icon: <CircleDashed aria-hidden="true" />, detail: 'No mapped rule was evaluated' },
}

export function CompliancePage({ context, onUnauthorized }: { context: TenantContext; onUnauthorized: () => void }) {
  const [framework, setFramework] = useState<ComplianceFramework>('nist-ssdf')
  const [team, setTeam] = useState('')
  const [teams, setTeams] = useState<Team[]>([])
  const [report, setReport] = useState<ComplianceReport | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    listTeams(context).then(setTeams).catch(() => setTeams([]))
  }, [context])

  useEffect(() => {
    let cancelled = false
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setLoading(true)
    getComplianceReport(context, framework, team || null)
      .then((next) => { if (!cancelled) { setReport(next); setError(null) } })
      .catch((reason) => {
        if (cancelled) return
        if (reason instanceof ApiError && reason.status === 401) return onUnauthorized()
        setError(reason instanceof ApiError ? reason.message : 'The compliance report could not be loaded.')
      })
      .finally(() => { if (!cancelled) setLoading(false) })
    return () => { cancelled = true }
  }, [context, framework, team, onUnauthorized])

  function download() {
    if (!report) return
    const blob = new Blob([JSON.stringify({ organization: context.slug ?? context.id, generated_at: new Date().toISOString(), team: team || null, ...report }, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `verideploy-compliance-${framework}${team ? `-${team}` : ''}.json`
    link.click()
    window.setTimeout(() => URL.revokeObjectURL(url), 1000)
  }

  return (
    <>
      <PageHeader
        title="Compliance"
        description="How each service's latest release decision supports common software-security frameworks. Use it to find gaps; it does not certify anything."
        actions={<button type="button" className="button button--secondary" onClick={download} disabled={!report}><Download /> Download report</button>}
      />
      <div className="filter-row">
        <Tabs label="Framework" value={framework} onChange={setFramework} items={FRAMEWORKS} />
        <Select value={team} onChange={setTeam} label="Filter by team" className="select--sm">
          <option value="">All teams</option>
          {teams.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
          <option value="shared">Shared</option>
        </Select>
      </div>
      {error ? (
        <Card><p className="inline-alert inline-alert--danger" role="alert"><XCircle aria-hidden="true" />{error}</p></Card>
      ) : report === null ? (
        <Card><SkeletonRows rows={5} label="Loading compliance report" /></Card>
      ) : (
        <div className={`table-page ${loading ? 'is-refreshing' : ''}`} aria-busy={loading}>
          <p className="inline-alert inline-alert--info page-alert" role="note"><Info aria-hidden="true" />{report.disclaimer} Based on {report.services_evaluated} service{report.services_evaluated === 1 ? '' : 's'} with an evaluated release.</p>
          <section className="kpi-grid" aria-label="Control summary">
            {(Object.keys(STATUS) as ControlStatus[]).map((key) => (
              <div key={key} className={`kpi kpi--static kpi--${STATUS[key].tone}`}>
                <span className="kpi__label"><span className="kpi__icon" aria-hidden="true">{STATUS[key].icon}</span>{STATUS[key].label}</span>
                <strong className="kpi__value">{report.counts[key] ?? 0}</strong>
                <small>{STATUS[key].detail}</small>
              </div>
            ))}
          </section>
          {report.services_evaluated === 0 ? (
            <Card><EmptyState icon={<ShieldCheck />} title="No evaluated releases yet">Controls are assessed from each service's latest policy decision. Run a demo or evaluate a release first.</EmptyState></Card>
          ) : (
            <Card title={report.framework_name} description="Controls and the rules that support them. Failing and at-risk controls list the services to fix." flush>
              <ul className="control-list" aria-label={`${report.framework_name} controls`}>
                {report.controls.map((control) => {
                  const state = STATUS[control.status]
                  return (
                    <li key={control.id} className="control">
                      <div className="control__head">
                        <code className="code-chip">{control.id}</code>
                        <strong>{control.title}</strong>
                        <span className={`pill pill--${state.tone}`}>{state.icon}{state.label}</span>
                      </div>
                      <small className="muted">Supported by {control.rules.join(', ')}</small>
                      {control.findings.length > 0 && (
                        <ul className="control__findings" aria-label={`Findings for ${control.id}`}>
                          {control.findings.map((finding) => (
                            <li key={`${finding.release_id}-${finding.rule_id}`}>
                              <a href={href.release(finding.release_id)}>{finding.workload_name}</a>
                              <span className="muted"> · {finding.team_name ?? 'Shared'} · </span>
                              <code className="code-chip">{finding.rule_id}</code>
                              <span> {finding.message}</span>
                              {finding.remediation && <span className="control__fix">Fix: {finding.remediation}</span>}
                            </li>
                          ))}
                        </ul>
                      )}
                    </li>
                  )
                })}
              </ul>
            </Card>
          )}
        </div>
      )}
    </>
  )
}

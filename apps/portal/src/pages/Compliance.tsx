import { AlertTriangle, CheckCircle2, CircleDashed, Download, Info, ShieldCheck, XCircle } from 'lucide-react'
import { useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import { ApiError, getComplianceReport, listTeams } from '../api'
import { Card, EmptyState, PageHeader, Select, SkeletonRows, Tabs } from '../components/ui'
import { href } from '../router'
import type { ComplianceFramework, ComplianceReport, ControlStatus, PlatformCheck, Team, TenantContext } from '../types'

const FRAMEWORKS: { value: ComplianceFramework; label: string }[] = [
  { value: 'nist-ssdf', label: 'NIST SSDF' },
  { value: 'soc2', label: 'SOC 2' },
  { value: 'iso-27001', label: 'ISO 27001' },
  { value: 'pci-dss', label: 'PCI DSS' },
  { value: 'hipaa', label: 'HIPAA' },
  { value: 'eu-cra', label: 'EU CRA' },
  { value: 'ai-governance', label: 'AI Act / ISO 42001' },
]

const STATUS: Record<ControlStatus, { label: string; tone: string; icon: ReactNode; detail: string }> = {
  met: { label: 'Met', tone: 'success', icon: <CheckCircle2 aria-hidden="true" />, detail: 'Everything evaluated passed' },
  at_risk: { label: 'At risk', tone: 'warning', icon: <AlertTriangle aria-hidden="true" />, detail: 'A rule or check needs attention' },
  failing: { label: 'Failing', tone: 'danger', icon: <XCircle aria-hidden="true" />, detail: 'A rule or check failed' },
  no_evidence: { label: 'No evidence', tone: 'neutral', icon: <CircleDashed aria-hidden="true" />, detail: 'Nothing has shown it yet' },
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
        description="How each service's latest release decision, and how your organization runs VeriDeploy, support common security frameworks. Use it to find gaps; it does not certify anything."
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
          <p className="inline-alert inline-alert--info page-alert" role="note"><Info aria-hidden="true" />{report.disclaimer} Based on {report.services_evaluated} {report.scope === 'All services' ? `service${report.services_evaluated === 1 ? '' : 's'}` : `of your ${report.scope}`} with an evaluated release.</p>
          {report.note && <p className="inline-alert inline-alert--warning page-alert" role="note"><AlertTriangle aria-hidden="true" />{report.note}</p>}
          <section className="kpi-grid" aria-label="Control summary">
            {(Object.keys(STATUS) as ControlStatus[]).map((key) => (
              <div key={key} className={`kpi kpi--static kpi--${STATUS[key].tone}`}>
                <span className="kpi__label"><span className="kpi__icon" aria-hidden="true">{STATUS[key].icon}</span>{STATUS[key].label}</span>
                <strong className="kpi__value">{report.counts[key] ?? 0}</strong>
                <small>{STATUS[key].detail}</small>
              </div>
            ))}
          </section>
          {report.services_evaluated === 0 && (
            <Card><EmptyState icon={<ShieldCheck />} title={report.scope === 'All services' ? 'No evaluated releases yet' : `None of your ${report.scope} has an evaluated release yet`}>Rule-based controls are assessed from each service's latest policy decision; until one exists, only platform checks give evidence.</EmptyState></Card>
          )}
          {report.platform_checks.length > 0 && (
            <Card title="Platform checks" description="Evidence from how your organization runs VeriDeploy, used by the controls below." flush>
              <ul className="check-list" aria-label="Platform checks">
                {report.platform_checks.map((check) => <CheckItem key={check.id} check={check} />)}
              </ul>
            </Card>
          )}
          <Card title={report.framework_name} description="Controls and the evidence that supports them. Failing and at-risk controls list what to fix." flush>
            <ul className="control-list" aria-label={`${report.framework_name} controls`}>
              {report.controls.map((control) => {
                const state = STATUS[control.status]
                const flagged = control.checks.filter((check) => check.status === 'failing' || check.status === 'at_risk')
                return (
                  <li key={control.id} className="control">
                    <div className="control__head">
                      <code className="code-chip">{control.id}</code>
                      <strong>{control.title}</strong>
                      <span className={`pill pill--${state.tone}`}>{state.icon}{state.label}</span>
                    </div>
                    <small className="muted">
                      {control.rules.length > 0 && <>Rules: {control.rules.join(', ')}</>}
                      {control.rules.length > 0 && control.checks.length > 0 && ' · '}
                      {control.checks.length > 0 && <>Platform checks: {control.checks.map((check) => check.title.toLowerCase()).join('; ')}</>}
                    </small>
                    {flagged.length > 0 && (
                      <ul className="control__findings" aria-label={`Platform findings for ${control.id}`}>
                        {flagged.map((check) => <li key={check.id}><strong>{check.title}.</strong> {check.detail}</li>)}
                      </ul>
                    )}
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
        </div>
      )}
    </>
  )
}

function CheckItem({ check }: { check: PlatformCheck }) {
  const state = STATUS[check.status]
  return (
    <li className="check-item">
      <span className={`pill pill--${state.tone}`}>{state.icon}{state.label}</span>
      <div><strong>{check.title}</strong><small>{check.detail}</small></div>
    </li>
  )
}

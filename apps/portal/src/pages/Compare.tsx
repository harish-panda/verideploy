import { ArrowLeftRight, GitCompare, XCircle } from 'lucide-react'
import { useEffect, useState } from 'react'
import { ApiError, getRelease, listReleases } from '../api'
import { StatusBadge } from '../components/StatusBadge'
import { Card, EmptyState, PageHeader, Select, SkeletonRows, Timestamp } from '../components/ui'
import { formatShortDateTime, shortDigest } from '../format'
import { href, navigate } from '../router'
import type { Decision, Evidence, ReleaseDetail, ReleaseListItem, TenantContext } from '../types'

const EVIDENCE: { kind: string; label: string }[] = [
  { kind: 'sbom', label: 'Dependency list (SBOM)' },
  { kind: 'vulnerability_scan', label: 'Vulnerability scan' },
  { kind: 'secret_scan', label: 'Secret scan' },
  { kind: 'signature', label: 'Image signature' },
  { kind: 'provenance', label: 'Build provenance' },
]

const OUTCOME_LABELS = { pass: 'Pass', warn: 'Warning', fail: 'Fail' } as const

/** The decision for the release's current evidence, which is the one that counts. */
function currentDecision(release: ReleaseDetail): Decision | null {
  const matching = release.decisions.filter((decision) => decision.evidence_revision === release.evidence_revision)
  const pool = matching.length ? matching : release.decisions
  return pool.at(-1) ?? null
}

/** The facts a reviewer compares for each scan, in plain words. */
function evidenceFact(evidence: Evidence | undefined): string {
  if (!evidence) return 'Not uploaded'
  const payload = evidence.payload as Record<string, unknown>
  const number = (key: string) => (typeof payload[key] === 'number' ? (payload[key] as number) : null)
  switch (evidence.kind) {
    case 'sbom':
      return number('components') === null ? evidence.status : `${number('components')} components`
    case 'vulnerability_scan':
      return `${number('critical') ?? 0} critical · ${number('high') ?? 0} high · ${number('medium') ?? 0} medium`
    case 'secret_scan':
      return `${number('findings') ?? 0} secret finding${number('findings') === 1 ? '' : 's'}`
    case 'signature':
    case 'provenance':
      return payload.verified ? 'Verified' : `Not verified${payload.failure_reason ? ` (${String(payload.failure_reason).replaceAll('_', ' ')})` : ''}`
    default:
      return evidence.status
  }
}

function deliverySummary(release: ReleaseDetail): string {
  const deployment = release.deployments[0]
  if (!deployment) return 'Not deployed'
  const rollout = release.rollouts.find((item) => item.deployment_id === deployment.id)
  const base = `${deployment.environment}: ${deployment.state.replace('_', ' ')}`
  return rollout ? `${base} · rollout ${rollout.state.replace('_', ' ')} at ${rollout.traffic_weight}%` : base
}

export function ComparePage({ context, a, b, onUnauthorized }: { context: TenantContext; a: string | null; b: string | null; onUnauthorized: () => void }) {
  const [left, setLeft] = useState<ReleaseDetail | null>(null)
  const [right, setRight] = useState<ReleaseDetail | null>(null)
  const [siblings, setSiblings] = useState<ReleaseListItem[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [onlyChanges, setOnlyChanges] = useState(true)

  useEffect(() => {
    if (!a) return
    let cancelled = false
    async function load() {
      try {
        const first = await getRelease(context, a!)
        const history = await listReleases(context, { workload_id: first.workload_id, sort: 'newest', limit: 100 })
        // Default to the release that came just before the chosen one.
        const index = history.items.findIndex((item) => item.id === first.id)
        const fallback = history.items[index + 1] ?? history.items.find((item) => item.id !== first.id)
        const secondId = b ?? fallback?.id ?? null
        const second = secondId ? await getRelease(context, secondId) : null
        if (cancelled) return
        setLeft(first)
        setRight(second)
        setSiblings(history.items)
        setError(null)
      } catch (reason) {
        if (cancelled) return
        if (reason instanceof ApiError && reason.status === 401) return onUnauthorized()
        setError(reason instanceof ApiError ? reason.message : 'The releases could not be loaded.')
      }
    }
    void load()
    return () => { cancelled = true }
  }, [context, a, b, onUnauthorized])

  if (!a) {
    return (
      <>
        <PageHeader title="Compare releases" />
        <Card><EmptyState icon={<GitCompare />} title="Choose a release first" action={<a className="button button--secondary" href={href.releases()}>Open releases</a>}>Open a release and select Compare to see what changed since the previous one.</EmptyState></Card>
      </>
    )
  }
  if (error) return <><PageHeader title="Compare releases" /><Card><p className="inline-alert inline-alert--danger" role="alert"><XCircle aria-hidden="true" />{error}</p></Card></>
  if (!left || siblings === null) return <><PageHeader title="Compare releases" /><Card><SkeletonRows rows={6} label="Loading releases" /></Card></>

  const option = (item: ReleaseListItem) => `${shortDigest(item.artifact_digest)} · ${formatShortDateTime(item.created_at)} · ${item.state.replace('_', ' ')}`
  const picker = (label: string, value: string | null, onPick: (id: string) => void, exclude: string | null) => (
    <label className="compare-picker">
      <span>{label}</span>
      <Select value={value ?? ''} onChange={onPick} label={label}>
        {value === null && <option value="">Choose a release</option>}
        {siblings.filter((item) => item.id !== exclude).map((item) => <option key={item.id} value={item.id}>{option(item)}</option>)}
      </Select>
    </label>
  )

  const leftDecision = currentDecision(left)
  const rightDecision = right ? currentDecision(right) : null
  const ruleIds = [...new Set([...(leftDecision?.rule_results ?? []), ...(rightDecision?.rule_results ?? [])].map((rule) => rule.rule_id))]
  const rules = ruleIds.map((ruleId) => {
    const before = rightDecision?.rule_results.find((rule) => rule.rule_id === ruleId) ?? null
    const after = leftDecision?.rule_results.find((rule) => rule.rule_id === ruleId) ?? null
    return { ruleId, before, after, changed: before?.outcome !== after?.outcome }
  }).sort((x, y) => Number(y.changed) - Number(x.changed) || x.ruleId.localeCompare(y.ruleId))
  const changedRules = rules.filter((rule) => rule.changed).length
  const evidence = EVIDENCE.map((item) => {
    const after = evidenceFact(left.evidence.find((entry) => entry.kind === item.kind))
    const before = right ? evidenceFact(right.evidence.find((entry) => entry.kind === item.kind)) : '—'
    return { ...item, before, after, changed: before !== after }
  })
  const visibleRules = onlyChanges ? rules.filter((rule) => rule.changed) : rules

  return (
    <>
      <PageHeader
        title="Compare releases"
        description={<>Two releases of <strong>{left.workload.name}</strong>: what changed in their scans, their policy results and their delivery.</>}
      />
      <div className="compare-pickers">
        {picker('Release', left.id, (id) => navigate(href.compare(id, right?.id ?? null)), null)}
        <button type="button" className="icon-button icon-button--bordered" aria-label="Swap the two releases" disabled={!right} onClick={() => right && navigate(href.compare(right.id, left.id))}><ArrowLeftRight /></button>
        {picker('Compared with', right?.id ?? null, (id) => navigate(href.compare(left.id, id)), left.id)}
      </div>
      {!right ? (
        <Card><EmptyState icon={<GitCompare />} title="This is the only release of this service">Create another release of {left.workload.name} to compare them.</EmptyState></Card>
      ) : (
        <>
          <div className="compare-grid">
            {[{ title: 'Release', release: left, decision: leftDecision }, { title: 'Compared with', release: right, decision: rightDecision }].map(({ title, release, decision }) => (
              <Card key={title} title={title} actions={<a className="button button--ghost button--sm" href={href.release(release.id)}>Open</a>}>
                <dl className="detail-list">
                  <div><dt>Status</dt><dd><StatusBadge state={release.state} /></dd></div>
                  <div><dt>Image</dt><dd><code className="code-chip" title={release.artifact_digest}>{shortDigest(release.artifact_digest)}</code></dd></div>
                  <div><dt>Commit</dt><dd><code className="code-chip">{release.commit_sha.slice(0, 7)}</code></dd></div>
                  <div><dt>Author</dt><dd>{release.created_by}</dd></div>
                  <div><dt>Created</dt><dd><Timestamp value={release.created_at} /></dd></div>
                  <div><dt>Decision</dt><dd>{decision ? `${decision.summary} (${decision.policy_version})` : 'Not evaluated yet'}</dd></div>
                  <div><dt>Delivery</dt><dd>{deliverySummary(release)}</dd></div>
                </dl>
              </Card>
            ))}
          </div>

          <Card
            id="compare-rules"
            title="Policy rules"
            description={changedRules ? `${changedRules} rule${changedRules === 1 ? '' : 's'} changed outcome.` : 'Every rule has the same outcome in both releases.'}
            actions={<label className="checkbox"><input type="checkbox" checked={onlyChanges} onChange={(event) => setOnlyChanges(event.target.checked)} /> Only show changes</label>}
            flush
          >
            {visibleRules.length === 0 ? (
              <div className="card__body muted">No differences. Clear “Only show changes” to see every rule.</div>
            ) : (
              <div className="table-wrap">
                <table className="data-table" aria-label="Policy rule comparison">
                  <thead><tr><th scope="col">Rule</th><th scope="col">Compared with</th><th scope="col">Release</th><th scope="col" className="hide-sm">Why</th></tr></thead>
                  <tbody>
                    {visibleRules.map((rule) => (
                      <tr key={rule.ruleId} className={rule.changed ? 'row--changed' : undefined}>
                        <td><code className="code-chip">{rule.ruleId}</code>{rule.changed && <span className="sr-only"> (changed)</span>}</td>
                        <td>{rule.before ? <span className={`signal signal--${rule.before.outcome === 'warn' ? 'unavailable' : rule.before.outcome}`}>{OUTCOME_LABELS[rule.before.outcome]}</span> : <span className="muted">Not run</span>}</td>
                        <td>{rule.after ? <span className={`signal signal--${rule.after.outcome === 'warn' ? 'unavailable' : rule.after.outcome}`}>{OUTCOME_LABELS[rule.after.outcome]}</span> : <span className="muted">Not run</span>}</td>
                        <td className="hide-sm muted">{rule.after?.message ?? rule.before?.message}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>

          <Card id="compare-evidence" title="Security scans" description="The facts each scan reported for its exact image." flush>
            <div className="table-wrap">
              <table className="data-table" aria-label="Security scan comparison">
                <thead><tr><th scope="col">Scan</th><th scope="col">Compared with</th><th scope="col">Release</th></tr></thead>
                <tbody>
                  {evidence.map((item) => (
                    <tr key={item.kind} className={item.changed ? 'row--changed' : undefined}>
                      <td><strong>{item.label}</strong>{item.changed && <span className="pill pill--info changed-flag">Changed</span>}</td>
                      <td className="muted">{item.before}</td>
                      <td>{item.after}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </>
      )}
    </>
  )
}

import { AlertTriangle, CheckCircle2, Scale, ShieldX, Wrench } from 'lucide-react'
import { useState } from 'react'
import { formatDateTime } from '../format'
import type { Decision, RuleResult } from '../types'
import { StatusBadge } from './StatusBadge'
import { EmptyState, Tabs } from './ui'

type Filter = 'all' | RuleResult['outcome']

const RANK = { fail: 0, warn: 1, pass: 2 }
const FILTERS: { value: Filter; label: string; tone?: 'danger' | 'warning' | 'success' }[] = [
  { value: 'all', label: 'All checks' },
  { value: 'fail', label: 'Failed', tone: 'danger' },
  { value: 'warn', label: 'Warnings', tone: 'warning' },
  { value: 'pass', label: 'Passed', tone: 'success' },
]

export function DecisionPanel({ decision }: { decision?: Decision }) {
  const [filter, setFilter] = useState<Filter>('all')

  if (!decision) {
    return (
      <section className="card" aria-labelledby="decision-title">
        <div className="card__header"><div><h2 id="decision-title">Policy check</h2><p>Waiting for results</p></div></div>
        <div className="card__body">
          <EmptyState icon={<Scale />} title="No decision yet">
            Once the security scans are in, the policy check explains exactly why a release passes or fails.
          </EmptyState>
        </div>
      </section>
    )
  }

  const ordered = [...decision.rule_results].sort((a, b) => RANK[a.outcome] - RANK[b.outcome])
  const counts = { all: ordered.length, fail: 0, warn: 0, pass: 0 }
  for (const rule of ordered) counts[rule.outcome] += 1
  const visible = filter === 'all' ? ordered : ordered.filter((rule) => rule.outcome === filter)

  return (
    <section className="card decision-panel" aria-labelledby="decision-title">
      <div className="card__header">
        <div>
          <h2 id="decision-title">{decision.summary}</h2>
          <p>Policy {decision.policy_version} · scan revision {decision.evidence_revision} · {formatDateTime(decision.decided_at)}</p>
        </div>
        <StatusBadge state={decision.outcome} />
      </div>
      <div className="card__tabs">
        <Tabs label="Filter checks" value={filter} onChange={setFilter} items={FILTERS.map((option) => ({ ...option, count: counts[option.value] }))} />
      </div>
      {visible.length === 0 ? (
        <div className="card__body"><p className="muted">No checks match this filter.</p></div>
      ) : (
        <ul className="rule-list" aria-label="Policy check results">
          {visible.map((rule) => {
            const Icon = rule.outcome === 'fail' ? ShieldX : rule.outcome === 'warn' ? AlertTriangle : CheckCircle2
            return (
              <li className={`rule rule--${rule.outcome}`} key={rule.rule_id}>
                <Icon className="rule__icon" aria-hidden="true" />
                <div className="rule__body">
                  <div className="rule__title">
                    <strong>{rule.message}</strong>
                    <span className={`severity severity--${rule.severity}`}>{rule.severity}</span>
                  </div>
                  <code>{rule.rule_id}</code>
                  {rule.remediation && (
                    <p className="remediation"><Wrench aria-hidden="true" /> {rule.remediation}</p>
                  )}
                </div>
              </li>
            )
          })}
        </ul>
      )}
    </section>
  )
}

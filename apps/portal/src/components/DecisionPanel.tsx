import { AlertTriangle, CheckCircle2, ShieldX, Wrench } from 'lucide-react'
import type { Decision } from '../types'
import { StatusBadge } from './StatusBadge'

export function DecisionPanel({ decision }: { decision?: Decision }) {
  if (!decision) {
    return (
      <section className="panel empty-panel" aria-labelledby="decision-title">
        <p className="eyebrow">Decision</p>
        <h2 id="decision-title">Waiting for evaluation</h2>
        <p>Add evidence and run the policy engine to produce an explainable decision.</p>
      </section>
    )
  }
  const ordered = [...decision.rule_results].sort((a, b) => {
    const rank = { fail: 0, warn: 1, pass: 2 }
    return rank[a.outcome] - rank[b.outcome]
  })
  return (
    <section className="panel decision-panel" aria-labelledby="decision-title">
      <div className="panel-heading">
        <div>
          <p className="eyebrow">Policy decision · {decision.policy_version}</p>
          <h2 id="decision-title">{decision.summary}</h2>
        </div>
        <StatusBadge state={decision.outcome} />
      </div>
      <div className="rules" aria-label="Policy rule results">
        {ordered.map((rule) => {
          const Icon = rule.outcome === 'fail' ? ShieldX : rule.outcome === 'warn' ? AlertTriangle : CheckCircle2
          return (
            <article className={`rule rule--${rule.outcome}`} key={rule.rule_id}>
              <Icon aria-hidden="true" size={20} />
              <div>
                <div className="rule-title">
                  <strong>{rule.message}</strong>
                  <span>{rule.severity}</span>
                </div>
                <code>{rule.rule_id}</code>
                {rule.remediation && (
                  <p className="remediation"><Wrench size={14} aria-hidden="true" /> {rule.remediation}</p>
                )}
              </div>
            </article>
          )
        })}
      </div>
    </section>
  )
}

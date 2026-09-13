import { Activity, CheckCircle2, GitBranch, HeartPulse, ShieldX, TimerReset } from 'lucide-react'
import type { Deployment, ProgressiveRollout } from '../types'

export function DeliveryPanel({
  deployment,
  rollout,
}: {
  deployment?: Deployment
  rollout?: ProgressiveRollout
}) {
  if (!deployment) {
    return (
      <section className="panel delivery-panel" aria-labelledby="delivery-title">
        <div className="panel-heading">
          <div><p className="eyebrow">GitOps delivery</p><h2 id="delivery-title">Waiting for an approved release</h2></div>
          <GitBranch aria-hidden="true" />
        </div>
        <p className="empty-copy">Only the current approved decision can create a deployment.</p>
      </section>
    )
  }
  const healthy = deployment.health_status === 'healthy'
  const rolloutSafe = rollout?.state === 'promoted'
  const rolloutStopped = rollout?.state === 'aborted' || rollout?.state === 'rolled_back'
  return (
    <section className="panel delivery-panel" aria-labelledby="delivery-title">
      <div className="panel-heading">
        <div><p className="eyebrow">GitOps delivery · {deployment.environment}</p><h2 id="delivery-title">{healthy ? 'Runtime verified' : 'Runtime needs attention'}</h2></div>
        {healthy ? <CheckCircle2 className="delivery-status delivery-status--healthy" aria-label="Runtime healthy" /> : <ShieldX className="delivery-status delivery-status--degraded" aria-label="Runtime degraded" />}
      </div>
      <div className="delivery-grid">
        <div><GitBranch /><span>GitOps sync</span><strong>{deployment.sync_status}</strong></div>
        <div><HeartPulse /><span>Runtime health</span><strong>{deployment.health_status}</strong></div>
        <div><Activity /><span>Rollout</span><strong>{deployment.replicas_ready}/{deployment.replicas_desired} ready</strong></div>
      </div>
      <p className="delivery-revision">Revision <code>{deployment.gitops_revision.slice(0, 16)}…</code> · namespace {deployment.namespace}</p>
      {rollout && (
        <div className="rollout-summary" aria-label="Progressive delivery decision">
          <div className="rollout-heading">
            <div>
              <span className="eyebrow">{rollout.strategy.replace('_', '-')} strategy</span>
              <strong>{rolloutSafe ? 'Candidate promoted' : rolloutStopped ? 'Candidate stopped safely' : 'Promotion in progress'}</strong>
            </div>
            <span className={`rollout-state rollout-state--${rollout.state}`}>{rollout.state.replace('_', ' ')}</span>
          </div>
          <div className="traffic-meter">
            <div className="traffic-meter__labels"><span>Stable</span><span>{rollout.traffic_weight}% candidate traffic</span></div>
            <div className="traffic-meter__track" aria-label={`${rollout.traffic_weight}% candidate traffic`}>
              <span style={{ width: `${rollout.traffic_weight}%` }} />
            </div>
          </div>
          <div className="rollout-facts">
            <div><Activity /><span>Current step</span><strong>{rollout.current_step.replace('_', ' ')}</strong></div>
            <div><HeartPulse /><span>Error budget</span><strong>≤ {rollout.thresholds.max_error_rate_percent ?? 1}%</strong></div>
            <div><TimerReset /><span>P95 latency</span><strong>≤ {rollout.thresholds.max_p95_latency_ms ?? 500} ms</strong></div>
          </div>
          <p className="rollout-reason">{rollout.decision_reason ?? 'Waiting for the first runtime analysis window.'}</p>
        </div>
      )}
    </section>
  )
}

import { Activity, CheckCircle2, GitBranch, HeartPulse, ShieldX, TimerReset } from 'lucide-react'
import type { Deployment, ProgressiveRollout } from '../types'
import { EmptyState } from './ui'

export function DeliveryPanel({
  deployment,
  rollout,
}: {
  deployment?: Deployment
  rollout?: ProgressiveRollout
}) {
  if (!deployment) {
    return (
      <section className="card delivery-panel" aria-labelledby="delivery-title">
        <div className="card__header"><div><h2 id="delivery-title">Deployment</h2><p>Waiting for approval</p></div></div>
        <div className="card__body">
          <EmptyState icon={<GitBranch />} title="Not deployed yet">
            Only approved releases can be deployed.
          </EmptyState>
        </div>
      </section>
    )
  }
  const healthy = deployment.health_status === 'healthy'
  const rolloutSafe = rollout?.state === 'promoted'
  const rolloutStopped = rollout?.state === 'aborted' || rollout?.state === 'rolled_back'
  const rolloutTone = rolloutSafe ? 'success' : rolloutStopped ? 'danger' : 'info'
  return (
    <section className="card delivery-panel" aria-labelledby="delivery-title">
      <div className="card__header">
        <div><h2 id="delivery-title">{healthy ? 'Deployment healthy' : 'Deployment needs attention'}</h2><p>Deployed via GitOps to {deployment.environment} · {deployment.namespace}</p></div>
        {healthy
          ? <span className="pill pill--success"><CheckCircle2 aria-label="Runtime healthy" /> Healthy</span>
          : <span className="pill pill--danger"><ShieldX aria-label="Runtime degraded" /> Degraded</span>}
      </div>
      <div className="card__body delivery-body">
        <dl className="stat-strip">
          <div><dt><GitBranch aria-hidden="true" /> Sync</dt><dd>{deployment.sync_status}</dd></div>
          <div><dt><HeartPulse aria-hidden="true" /> Health</dt><dd>{deployment.health_status}</dd></div>
          <div><dt><Activity aria-hidden="true" /> Replicas</dt><dd>{deployment.replicas_ready}/{deployment.replicas_desired} ready</dd></div>
        </dl>
        <p className="muted small">Revision <code>{deployment.gitops_revision.slice(0, 16)}…</code></p>
        {rollout && (
          <div className="rollout" aria-label="Progressive delivery decision">
            <div className="rollout__header">
              <div>
                <span className="overline">{rollout.strategy === 'canary' ? 'Gradual (canary) rollout' : 'Blue-green rollout'}</span>
                <strong>{rolloutSafe ? 'New version fully rolled out' : rolloutStopped ? 'New version stopped safely' : 'Rollout in progress'}</strong>
              </div>
              <span className={`pill pill--${rolloutTone}`}>{rollout.state.replace('_', ' ')}</span>
            </div>
            <div className="traffic">
              <div className="traffic__labels"><span>Current version</span><span>{rollout.traffic_weight}% on new version</span></div>
              <div className={`traffic__track traffic__track--${rolloutTone}`} aria-label={`${rollout.traffic_weight}% of traffic on new version`}>
                <span style={{ width: `${rollout.traffic_weight}%` }} />
              </div>
            </div>
            <dl className="stat-strip stat-strip--compact">
              <div><dt><Activity aria-hidden="true" /> Step</dt><dd>{rollout.current_step.replace('_', ' ')}</dd></div>
              <div><dt><HeartPulse aria-hidden="true" /> Max error rate</dt><dd>≤ {rollout.thresholds.max_error_rate_percent ?? 1}%</dd></div>
              <div><dt><TimerReset aria-hidden="true" /> Max latency</dt><dd>≤ {rollout.thresholds.max_p95_latency_ms ?? 500} ms</dd></div>
            </dl>
            <p className="rollout__reason">{rollout.decision_reason ?? 'Waiting for the first health check.'}</p>
          </div>
        )}
      </div>
    </section>
  )
}

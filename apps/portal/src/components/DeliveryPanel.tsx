import { Activity, CheckCircle2, GitBranch, HeartPulse, ShieldX } from 'lucide-react'
import type { Deployment } from '../types'

export function DeliveryPanel({ deployment }: { deployment?: Deployment }) {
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
    </section>
  )
}

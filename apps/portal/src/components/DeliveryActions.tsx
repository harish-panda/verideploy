import { LoaderCircle, Pause, Play, Rocket, RotateCcw, Square, XCircle } from 'lucide-react'
import { useEffect, useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import { actOnRollout, ApiError, approveRollout, deployRelease, listReleases, startRollout } from '../api'
import type { DeploymentPlan } from '../api'
import { ACTION_LABELS } from '../delivery'
import type { RolloutChoice } from '../delivery'
import { formatDateTime, shortDigest } from '../format'
import type { Deployment, ProgressiveRollout, ReleaseDetail, TenantContext } from '../types'
import { Modal, RadioCards, Select } from './ui'

const NO_STABLE = `sha256:${'0'.repeat(64)}`

function describe(reason: unknown, fallback: string) {
  return reason instanceof ApiError ? reason.message : fallback
}

function ErrorLine({ error }: { error: string | null }) {
  return error ? <p className="inline-alert inline-alert--danger" role="alert"><XCircle aria-hidden="true" />{error}</p> : null
}

const STRATEGIES: { value: DeploymentPlan['strategy']; label: string; description: string }[] = [
  { value: 'canary', label: 'Canary', description: 'Shifts traffic in steps and stops by itself if errors or latency rise.' },
  { value: 'blue_green', label: 'Blue-green', description: 'Runs the new version beside the old one and switches all traffic after checks.' },
  { value: 'rolling', label: 'Rolling', description: 'Replaces pods gradually, with no traffic analysis.' },
]

/** Turns an approved release into digest-pinned desired state; Argo CD applies it and reports back. */
export function DeployDialog({ context, release, onClose, onDone }: { context: TenantContext; release: ReleaseDetail; onClose: () => void; onDone: (message: string) => void }) {
  const [plan, setPlan] = useState<DeploymentPlan>({ environment: 'production', strategy: 'canary', replicas: 2 })
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function submit(event: FormEvent) {
    event.preventDefault()
    setSaving(true)
    setError(null)
    try {
      const deployment = await deployRelease(context, release.id, { ...plan, environment: plan.environment.trim() })
      onDone(`Deployment to ${deployment.environment} written at revision ${deployment.gitops_revision.slice(0, 12)}. Argo CD applies it on its next sync.`)
    } catch (reason) {
      setError(describe(reason, 'The release could not be deployed.'))
      setSaving(false)
    }
  }

  return (
    <Modal
      title={`Deploy ${release.workload.name}?`}
      description="Only this approved image can be deployed; the manifest names its digest, never a tag."
      onClose={onClose}
      footer={<>
        <button type="button" className="button button--secondary" onClick={onClose}>Cancel</button>
        <button type="submit" form="deploy-form" className="button button--primary" disabled={saving}>{saving ? <LoaderCircle className="spin" /> : <Rocket />} Deploy</button>
      </>}
    >
      <form id="deploy-form" className="form-stack" onSubmit={(event) => void submit(event)}>
        <ErrorLine error={error} />
        <ul className="consequence-list" aria-label="What will happen">
          <li>A deployment manifest pinned to <code>{shortDigest(release.artifact_digest)}</code> is written for GitOps.</li>
          <li>Argo CD applies it on its next sync; this page shows sync and health as they are reported.</li>
          {plan.strategy !== 'rolling' && <li>Once the deployment is verified, you start the {plan.strategy === 'canary' ? 'canary' : 'blue-green'} rollout from this page.</li>}
        </ul>
        <div className="field-row">
          <div className="field"><label htmlFor="deploy-environment">Environment</label><input id="deploy-environment" value={plan.environment} onChange={(event) => setPlan({ ...plan, environment: event.target.value })} pattern="[a-z][a-z0-9\-]{1,39}" required /></div>
          <div className="field"><label htmlFor="deploy-replicas">Replicas</label><input id="deploy-replicas" type="number" min={1} max={5} value={plan.replicas} onChange={(event) => setPlan({ ...plan, replicas: Number(event.target.value) })} required /></div>
        </div>
        <RadioCards<DeploymentPlan['strategy']> name="deploy-strategy" legend="How to roll it out" options={STRATEGIES} value={plan.strategy} onChange={(strategy) => setPlan({ ...plan, strategy })} />
      </form>
    </Modal>
  )
}

/** Starts the canary or blue-green rollout of a verified deployment. */
export function StartRolloutDialog({ context, release, deployment, onClose, onDone }: { context: TenantContext; release: ReleaseDetail; deployment: Deployment; onClose: () => void; onDone: (message: string) => void }) {
  const [candidates, setCandidates] = useState<{ digest: string; label: string }[] | null>(null)
  const [stable, setStable] = useState(NO_STABLE)
  const [manual, setManual] = useState<'auto' | 'manual'>('auto')
  const [thresholds, setThresholds] = useState({ max_error_rate_percent: 1, max_p95_latency_ms: 500, min_availability_percent: 99, min_sample_count: 100 })
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)

  // Earlier approved images of this service are the versions traffic can return to.
  useEffect(() => {
    let active = true
    listReleases(context, { workload_id: release.workload.id, state: 'approved', limit: 25 })
      .then((page) => {
        if (!active) return
        const earlier = page.items.filter((item) => item.id !== release.id && item.artifact_digest !== release.artifact_digest)
        setCandidates(earlier.map((item) => ({ digest: item.artifact_digest, label: `${shortDigest(item.artifact_digest)} · ${formatDateTime(item.created_at)}` })))
        if (earlier[0]) setStable(earlier[0].artifact_digest)
      })
      .catch(() => { if (active) setCandidates([]) })
    return () => { active = false }
  }, [context, release])

  async function submit(event: FormEvent) {
    event.preventDefault()
    setSaving(true)
    setError(null)
    try {
      await startRollout(context, deployment.id, { stable_digest: stable, auto_promote: manual === 'auto', requires_manual_approval: manual === 'manual', thresholds })
      onDone('Rollout started. Runtime analysis now decides each step against the thresholds.')
    } catch (reason) {
      setError(describe(reason, 'The rollout could not be started.'))
      setSaving(false)
    }
  }

  const number = (key: keyof typeof thresholds, label: string, props: { min: number; max: number; step?: number }) => (
    <div className="field"><label htmlFor={`rollout-${key}`}>{label}</label><input id={`rollout-${key}`} type="number" {...props} value={thresholds[key]} onChange={(event) => setThresholds({ ...thresholds, [key]: Number(event.target.value) })} required /></div>
  )

  return (
    <Modal
      title="Start the rollout?"
      description={`${deployment.strategy === 'canary' ? 'Canary' : 'Blue-green'} rollout of ${shortDigest(release.artifact_digest)} in ${deployment.environment}.`}
      onClose={onClose}
      footer={<>
        <button type="button" className="button button--secondary" onClick={onClose}>Cancel</button>
        <button type="submit" form="rollout-form" className="button button--primary" disabled={saving || candidates === null}>{saving ? <LoaderCircle className="spin" /> : <Play />} Start rollout</button>
      </>}
    >
      <form id="rollout-form" className="form-stack" onSubmit={(event) => void submit(event)}>
        <ErrorLine error={error} />
        <ul className="consequence-list" aria-label="What will happen">
          <li>Traffic moves to the new version step by step while each step's metrics are checked.</li>
          <li>If a threshold is broken, traffic returns to the stable version by itself.</li>
        </ul>
        <div className="field">
          <label htmlFor="rollout-stable">Stable version to return to</label>
          <Select id="rollout-stable" value={stable} onChange={setStable}>
            {(candidates ?? []).map((item) => <option key={item.digest} value={item.digest}>{item.label}</option>)}
            <option value={NO_STABLE}>None: this is the first release of the service</option>
          </Select>
        </div>
        <RadioCards<'auto' | 'manual'>
          name="rollout-promotion"
          legend="When every check passes"
          value={manual}
          onChange={setManual}
          options={[
            { value: 'auto', label: 'Promote automatically', description: 'Moves to full traffic as soon as the analysis passes.' },
            { value: 'manual', label: 'Wait for an approver', description: 'Pauses before full traffic until someone other than the release author approves.' },
          ]}
        />
        <div className="field-row">
          {number('max_error_rate_percent', 'Max error rate (%)', { min: 0, max: 100, step: 0.1 })}
          {number('max_p95_latency_ms', 'Max p95 latency (ms)', { min: 1, max: 120000 })}
        </div>
        <div className="field-row">
          {number('min_availability_percent', 'Min availability (%)', { min: 0, max: 100, step: 0.01 })}
          {number('min_sample_count', 'Min requests per check', { min: 1, max: 1000000 })}
        </div>
      </form>
    </Modal>
  )
}

const ACTIONS: Record<RolloutChoice, { title: string; confirm: string; tone: 'primary' | 'danger'; icon: ReactNode; consequences: (rollout: ProgressiveRollout) => string[] }> = {
  pause: { title: 'Pause the rollout?', confirm: 'Pause rollout', tone: 'primary', icon: <Pause />, consequences: (r) => [`Traffic stays at ${r.traffic_weight}% on the new version.`, 'Analysis stops moving it forward until someone resumes it.'] },
  resume: { title: 'Resume the rollout?', confirm: 'Resume rollout', tone: 'primary', icon: <Play />, consequences: () => ['Runtime analysis continues from the current step.'] },
  abort: { title: 'Abort the rollout?', confirm: 'Abort rollout', tone: 'danger', icon: <Square />, consequences: (r) => [`All traffic returns to the stable version ${stableName(r)}.`, 'The new version is marked degraded; the release stays in the history.'] },
  rollback: { title: 'Roll back this release?', confirm: 'Roll back', tone: 'danger', icon: <RotateCcw />, consequences: (r) => [`All traffic returns to the stable version ${stableName(r)}.`, 'The deployment is marked rolled back; the release and its evidence stay for audit.'] },
  approve: { title: 'Approve full traffic?', confirm: 'Approve promotion', tone: 'primary', icon: <Rocket />, consequences: (r) => [`Traffic moves from ${r.traffic_weight}% to 100% on the new version.`, 'Your name and reason are recorded as the approval.'] },
}

function stableName(rollout: ProgressiveRollout) {
  return rollout.stable_digest === NO_STABLE ? '(none recorded, so the new version is removed)' : shortDigest(rollout.stable_digest)
}

export function RolloutActionDialog({ context, rollout, choice, onClose, onDone }: { context: TenantContext; rollout: ProgressiveRollout; choice: RolloutChoice; onClose: () => void; onDone: (message: string) => void }) {
  const config = ACTIONS[choice]
  const [reason, setReason] = useState('')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function submit(event: FormEvent) {
    event.preventDefault()
    setSaving(true)
    setError(null)
    try {
      const next = choice === 'approve' ? await approveRollout(context, rollout.id, reason.trim()) : await actOnRollout(context, rollout.id, choice, reason.trim())
      onDone(`Rollout is now ${next.state.replace('_', ' ')}.`)
    } catch (reason) {
      setError(describe(reason, 'The rollout could not be changed.'))
      setSaving(false)
    }
  }

  return (
    <Modal
      title={config.title}
      onClose={onClose}
      footer={<>
        <button type="button" className="button button--secondary" onClick={onClose}>Cancel</button>
        <button type="submit" form="rollout-action-form" className={`button ${config.tone === 'danger' ? 'button--danger' : 'button--primary'}`} disabled={saving || reason.trim().length < 5}>{saving ? <LoaderCircle className="spin" /> : config.icon} {config.confirm}</button>
      </>}
    >
      <form id="rollout-action-form" className="form-stack" onSubmit={(event) => void submit(event)}>
        <ErrorLine error={error} />
        <ul className="consequence-list" aria-label="What will happen">{config.consequences(rollout).map((line) => <li key={line}>{line}</li>)}</ul>
        <div className="field">
          <label htmlFor="rollout-reason">Reason</label>
          <textarea id="rollout-reason" rows={3} minLength={5} maxLength={500} value={reason} onChange={(event) => setReason(event.target.value)} placeholder="For example: error rate rose after the deploy, see INC-42." required />
          <p className="field__hint">At least 5 characters. It is recorded in the audit log.</p>
        </div>
      </form>
    </Modal>
  )
}

/** A rollout control; abort and roll back are styled as destructive. */
export function RolloutActionButton({ choice, onClick }: { choice: RolloutChoice; onClick: () => void }) {
  const tone = choice === 'abort' || choice === 'rollback' ? 'button--danger' : choice === 'approve' ? 'button--primary' : 'button--secondary'
  return <button type="button" className={`button ${tone}`} onClick={onClick}>{ACTIONS[choice].icon} {ACTION_LABELS[choice]}</button>
}

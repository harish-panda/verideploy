import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { Deployment, ProgressiveRollout } from '../types'
import { DeliveryPanel } from './DeliveryPanel'

const deployment: Deployment = {
  id: 'deployment-1',
  tenant_id: 'tenant-1',
  release_id: 'release-1',
  environment: 'staging',
  namespace: 'vd-demo',
  strategy: 'canary',
  state: 'healthy',
  sync_status: 'synced',
  health_status: 'healthy',
  gitops_revision: 'a'.repeat(64),
  desired_digest: `sha256:${'b'.repeat(64)}`,
  observed_digest: `sha256:${'b'.repeat(64)}`,
  replicas_desired: 2,
  replicas_ready: 2,
  desired_manifest: {},
  last_sync_at: '2026-09-13T12:00:00Z',
  last_verified_at: '2026-09-13T12:01:00Z',
  created_at: '2026-09-13T11:59:00Z',
}

const rollout: ProgressiveRollout = {
  id: 'rollout-1',
  tenant_id: 'tenant-1',
  deployment_id: deployment.id,
  strategy: 'canary',
  state: 'promoted',
  current_step: 'completed',
  traffic_weight: 100,
  stable_digest: `sha256:${'a'.repeat(64)}`,
  candidate_digest: deployment.desired_digest,
  auto_promote: true,
  requires_approval: false,
  approved_by: null,
  thresholds: { max_error_rate_percent: 1, max_p95_latency_ms: 500 },
  last_decision: 'promote',
  decision_reason: 'All runtime thresholds passed.',
  created_at: '2026-09-13T12:02:00Z',
  updated_at: '2026-09-13T12:03:00Z',
  finished_at: '2026-09-13T12:03:00Z',
}

describe('DeliveryPanel', () => {
  it('shows promoted candidate traffic and thresholds', () => {
    render(<DeliveryPanel deployment={deployment} rollout={rollout} />)

    expect(screen.getByText('New version fully rolled out')).toBeVisible()
    expect(screen.getByText('100% on new version')).toBeVisible()
    expect(screen.getByLabelText('100% of traffic on new version')).toBeVisible()
    expect(screen.getByText('≤ 1%')).toBeVisible()
  })

  it('uses explicit aborted text in addition to danger color', () => {
    render(
      <DeliveryPanel
        deployment={{ ...deployment, state: 'degraded', health_status: 'degraded' }}
        rollout={{
          ...rollout,
          state: 'aborted',
          traffic_weight: 0,
          current_step: 'stable_restored',
          last_decision: 'abort',
          decision_reason: 'Runtime thresholds failed: error_rate.',
        }}
      />,
    )

    expect(screen.getByText('New version stopped safely')).toBeVisible()
    expect(screen.getByText('aborted')).toBeVisible()
    expect(screen.getByText('0% on new version')).toBeVisible()
  })
})

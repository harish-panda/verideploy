import type { RolloutAction } from './api'
import type { ProgressiveRollout } from './types'

export type RolloutChoice = RolloutAction | 'approve'

export const ACTION_LABELS: Record<RolloutChoice, string> = { pause: 'Pause', resume: 'Resume', abort: 'Abort', rollback: 'Roll back', approve: 'Approve promotion' }

/** Which rollout controls apply in each state, matching act_on_progressive_rollout in the API. */
export function rolloutChoices(rollout: ProgressiveRollout): RolloutAction[] {
  switch (rollout.state) {
    case 'progressing': return ['pause', 'abort']
    case 'paused': return ['resume', 'abort']
    case 'awaiting_approval': return ['abort']
    case 'promoted':
    case 'aborted': return ['rollback']
    default: return []
  }
}

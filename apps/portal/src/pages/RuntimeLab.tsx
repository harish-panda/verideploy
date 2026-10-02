import { LiveAgentPanel } from '../components/LiveAgentPanel'
import { RuntimeWorkloadsPanel } from '../components/RuntimeWorkloadsPanel'
import { PageHeader } from '../components/ui'
import type { TenantContext } from '../types'

export function RuntimeLab({ context }: { context: TenantContext }) {
  return (
    <>
      <PageHeader title="Runtime lab" description="Check that the API, the release-advisor AI agent and the MCP server are running, then send the agent a live request." />
      <RuntimeWorkloadsPanel context={context} />
      <LiveAgentPanel context={context} />
    </>
  )
}

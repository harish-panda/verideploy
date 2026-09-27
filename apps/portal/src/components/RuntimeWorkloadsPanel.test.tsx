import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { RuntimeWorkloadsPanel } from './RuntimeWorkloadsPanel'

const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status })

const agentHealth = {
  status: 'ready', service: 'agent', engine: 'deterministic-offline',
  mcp: { status: 'ready', protocol: '2026-07-28', tools: ['assess_release_readiness'] },
}

const agentRun = {
  service: 'agent', engine: 'deterministic-offline', mcp_protocol: '2026-07-28',
  discovered_tools: ['assess_release_readiness'], tool_called: 'assess_release_readiness',
  tool_result: { recommendation: 'accept' }, answer: 'Recommendation: ACCEPT.',
  trace: [
    { step: 1, action: 'inspect', detail: 'Read the snapshot.' },
    { step: 2, action: 'discover', detail: 'Discovered MCP tools.' },
    { step: 3, action: 'call_tool', detail: 'Called the tool.' },
    { step: 4, action: 'explain', detail: 'Produced the answer.' },
  ],
}

describe('RuntimeWorkloadsPanel', () => {
  // This project does not enable Vitest globals, so Testing Library cleanup is explicit.
  afterEach(() => {
    cleanup()
    vi.restoreAllMocks()
  })

  it('checks services on open and shows the MCP tool trace', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input)
      if (url.endsWith('/agent/api/v1/agent/runs')) return json(agentRun)
      if (url.endsWith('/agent/health/ready')) return json(agentHealth)
      return json({ status: 'ready' })
    })

    render(<RuntimeWorkloadsPanel />)
    await waitFor(() => expect(screen.getAllByText('ready')).toHaveLength(3))
    expect(screen.getByText(/Last checked at/)).toBeVisible()
    expect(screen.queryByLabelText('How to start the offline services')).toBeNull()

    fireEvent.click(screen.getByRole('button', { name: /ask the agent/i }))
    expect(await screen.findByText('Recommendation: ACCEPT.')).toBeVisible()
    expect(screen.getByText('assess_release_readiness')).toBeVisible()
    expect(screen.getByRole('list', { name: 'Agent execution trace' })).toBeVisible()
  })

  it('shows start commands only for the services that are offline', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      if (String(input).endsWith('/agent/health/ready')) throw new TypeError('connection refused')
      return json({ status: 'ready' })
    })

    render(<RuntimeWorkloadsPanel />)
    const help = await screen.findByLabelText('How to start the offline services')
    expect(help).toHaveTextContent('Start the 2 offline services')
    expect(help).toHaveTextContent('demo_workloads.mcp_server:app')
    expect(help).toHaveTextContent('demo_workloads.agent:app')
    expect(help).not.toHaveTextContent('verideploy.main:app')
    expect(help).toHaveTextContent('docker compose --profile workloads up -d mcp-server agent')

    fireEvent.click(screen.getByRole('button', { name: /ask the agent/i }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Use the start commands below.')
  })
})

import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { RuntimeWorkloadsPanel } from './RuntimeWorkloadsPanel'

describe('RuntimeWorkloadsPanel', () => {
  afterEach(() => vi.restoreAllMocks())

  it('shows all three live workloads and the MCP tool trace', async () => {
    vi.spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(new Response(JSON.stringify({ status: 'ready' }), { status: 200 }))
      .mockResolvedValueOnce(new Response(JSON.stringify({
        status: 'ready', service: 'agent', engine: 'deterministic-offline',
        mcp: { status: 'ready', protocol: '2026-07-28', tools: ['assess_release_readiness'] },
      }), { status: 200 }))
      .mockResolvedValueOnce(new Response(JSON.stringify({ status: 'ready' }), { status: 200 }))
      .mockResolvedValueOnce(new Response(JSON.stringify({
        status: 'ready', service: 'agent', engine: 'deterministic-offline',
        mcp: { status: 'ready', protocol: '2026-07-28', tools: ['assess_release_readiness'] },
      }), { status: 200 }))
      .mockResolvedValueOnce(new Response(JSON.stringify({
        service: 'agent', engine: 'deterministic-offline', mcp_protocol: '2026-07-28',
        discovered_tools: ['assess_release_readiness'], tool_called: 'assess_release_readiness',
        tool_result: { recommendation: 'accept' }, answer: 'Recommendation: ACCEPT.',
        trace: [
          { step: 1, action: 'inspect', detail: 'Read the snapshot.' },
          { step: 2, action: 'discover', detail: 'Discovered MCP tools.' },
          { step: 3, action: 'call_tool', detail: 'Called the tool.' },
          { step: 4, action: 'explain', detail: 'Produced the answer.' },
        ],
      }), { status: 200 }))

    render(<RuntimeWorkloadsPanel />)
    fireEvent.click(screen.getByRole('button', { name: /check services/i }))
    await waitFor(() => expect(screen.getAllByText('ready')).toHaveLength(3))

    fireEvent.click(screen.getByRole('button', { name: /run agent \+ mcp/i }))
    expect(await screen.findByText('Recommendation: ACCEPT.')).toBeVisible()
    expect(screen.getByText('assess_release_readiness')).toBeVisible()
    expect(screen.getByRole('list', { name: 'Agent execution trace' })).toBeVisible()
  })
})

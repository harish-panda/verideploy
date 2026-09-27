import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { WorkloadProfilePanel } from './WorkloadProfilePanel'

describe('WorkloadProfilePanel', () => {
  it('explains the MCP authorization boundary', () => {
    render(<WorkloadProfilePanel workload={{
      id: 'workload-1', tenant_id: 'tenant-1', project_id: 'project-1',
      name: 'Runbook MCP', workload_type: 'mcp_server', created_at: '2026-09-13T00:00:00Z',
      profile: {
        profile_version: '1', protocol_version: '2026-07-28',
        tools: [{ name: 'search_runbooks' }],
      },
    }} />)

    expect(screen.getByRole('heading', { name: 'Runbook MCP' })).toBeVisible()
    expect(screen.getByText('MCP server')).toBeVisible()
    expect(screen.getByText('Protocol 2026-07-28')).toBeVisible()
    expect(screen.getByText('Sign-in is locked to this server')).toBeVisible()
    expect(screen.getByLabelText('MCP server safety checks')).toBeVisible()
  })
})

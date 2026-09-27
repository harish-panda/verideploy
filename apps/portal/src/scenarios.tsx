import { Activity, Bot, ServerCog, ShieldCheck, ShieldX } from 'lucide-react'
import type { ReactNode } from 'react'

export type ScenarioKind = 'safe' | 'blocked' | 'unhealthy' | 'agent' | 'mcp'

export const SCENARIOS: { kind: ScenarioKind; label: string; detail: string; icon: ReactNode }[] = [
  { kind: 'safe', label: 'Passing release', detail: 'Clean scans, approved, and rolled out', icon: <ShieldCheck /> },
  { kind: 'unhealthy', label: 'Failing rollout', detail: 'Approved, but errors spike and the rollout stops', icon: <Activity /> },
  { kind: 'blocked', label: 'Blocked release', detail: 'Critical vulnerabilities stop the release', icon: <ShieldX /> },
  { kind: 'agent', label: 'AI agent release', detail: 'An AI agent with tool and approval checks', icon: <Bot /> },
  { kind: 'mcp', label: 'MCP server release', detail: 'An MCP server with sign-in and consent checks', icon: <ServerCog /> },
]

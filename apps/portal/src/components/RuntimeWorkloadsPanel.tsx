import { Bot, CheckCircle2, CloudCog, LoaderCircle, Play, ServerCog, Terminal, XCircle } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import { ApiError, getRuntimeWorkloadStatus, runRuntimeAgentDemo } from '../api'
import type { AgentRunResult, RuntimeWorkloadStatus, TenantContext } from '../types'
import { CopyButton } from './ui'

// Commands run from the repository root; they match docs/operations/THREE-WORKLOAD-DEMO.md.
const START_COMMANDS = {
  api: '.venv/bin/uvicorn verideploy.main:app --app-dir apps/api/src --port 8000 --reload',
  mcp: '.venv/bin/uvicorn verideploy.demo_workloads.mcp_server:app --app-dir apps/api/src --port 8002',
  agent: 'VERIDEPLOY_MCP_URL=http://127.0.0.1:8002/mcp .venv/bin/uvicorn verideploy.demo_workloads.agent:app --app-dir apps/api/src --port 8001',
  docker: 'docker compose --profile workloads up -d mcp-server agent',
}

const EMPTY_STATUS: RuntimeWorkloadStatus = {
  controlPlane: 'offline',
  agent: 'offline',
  mcpServer: 'offline',
  agentEngine: null,
  mcpProtocol: null,
  mcpTools: [],
}

export function RuntimeWorkloadsPanel({ context }: { context?: TenantContext } = {}) {
  const [status, setStatus] = useState<RuntimeWorkloadStatus>(EMPTY_STATUS)
  const [checked, setChecked] = useState(false)
  const [checkedAt, setCheckedAt] = useState<Date | null>(null)
  const [loading, setLoading] = useState<'check' | 'run' | null>(null)
  const [result, setResult] = useState<AgentRunResult | null>(null)
  const [error, setError] = useState<string | null>(null)

  const check = useCallback(async () => {
    setLoading('check')
    setError(null)
    try {
      setStatus(await getRuntimeWorkloadStatus())
      setChecked(true)
      setCheckedAt(new Date())
    } finally {
      setLoading(null)
    }
  }, [])

  useEffect(() => {
    // Checking service health on open is the intended external synchronization for this page.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void check()
  }, [check])

  async function run() {
    setLoading('run')
    setError(null)
    try {
      const nextStatus = await getRuntimeWorkloadStatus()
      setStatus(nextStatus)
      setChecked(true)
      setCheckedAt(new Date())
      if (nextStatus.agent !== 'ready' || nextStatus.mcpServer !== 'ready') {
        throw new ApiError('The agent and MCP server both need to be running. Use the start commands below.', 503)
      }
      setResult(await runRuntimeAgentDemo(context))
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'The runtime demonstration failed.')
    } finally {
      setLoading(null)
    }
  }

  return (
    <section className="card runtime-panel" aria-labelledby="runtime-title">
      <div className="card__header">
        <div>
          <h2 id="runtime-title">Live services</h2>
          <p>
            Three separate processes. The AI agent finds a read-only tool on the MCP server and
            uses it to answer a question about release readiness.
          </p>
        </div>
        <div className="card__actions">
          <button className="button button--secondary" disabled={loading !== null} onClick={() => void check()}>
            {loading === 'check' ? <LoaderCircle className="spin" /> : <CloudCog />}
            Check services
          </button>
          <button className="button button--primary" disabled={loading !== null} onClick={() => void run()}>
            {loading === 'run' ? <LoaderCircle className="spin" /> : <Play />}
            Ask the agent
          </button>
        </div>
      </div>

      <div className="card__body runtime-body">
        <div className="runtime-grid" aria-live="polite">
          <RuntimeCard
            icon={<CloudCog />}
            name="API"
            detail="VeriDeploy core service"
            status={checked ? status.controlPlane : 'unchecked'}
          />
          <RuntimeCard
            icon={<Bot />}
            name="AI agent"
            detail={status.agentEngine ?? 'Release advisor'}
            status={checked ? status.agent : 'unchecked'}
          />
          <RuntimeCard
            icon={<ServerCog />}
            name="MCP server"
            detail={status.mcpProtocol ? `Protocol ${status.mcpProtocol}` : 'Read-only release tools'}
            status={checked ? status.mcpServer : 'unchecked'}
          />
        </div>

        {checkedAt && <p className="muted small" aria-live="polite">{loading === 'check' ? 'Checking…' : `Last checked at ${checkedAt.toLocaleTimeString()}`}</p>}
        {error && <p className="inline-alert inline-alert--danger" role="alert"><XCircle aria-hidden="true" />{error}</p>}
        {checked && loading !== 'check' && <StartCommands status={status} />}
        {result && (
          <div className="agent-result" aria-label="Agent to MCP result">
            <div className="agent-result__answer">
              <span className="overline">Agent answer</span>
              <strong>{result.answer}</strong>
            </div>
            <dl className="detail-list detail-list--grid">
              <div><dt>MCP protocol</dt><dd>{result.mcp_protocol}</dd></div>
              <div><dt>Tool called</dt><dd>{result.tool_called}</dd></div>
              <div><dt>Recommendation</dt><dd>{result.tool_result.recommendation ?? 'Explained'}</dd></div>
              <div><dt>Agent engine</dt><dd>{result.engine}</dd></div>
            </dl>
            <ol className="agent-trace" aria-label="Agent execution trace">
              {result.trace.map((item) => <li key={item.step}><span className="agent-trace__step">{item.step}</span><div><strong>{item.action}</strong><small>{item.detail}</small></div></li>)}
            </ol>
          </div>
        )}
      </div>
    </section>
  )
}

function RuntimeCard({ icon, name, detail, status }: {
  icon: ReactNode
  name: string
  detail: string
  status: 'ready' | 'offline' | 'unchecked'
}) {
  return (
    <article className={`runtime-card runtime-card--${status}`}>
      <span className="runtime-card__icon" aria-hidden="true">{icon}</span>
      <div className="runtime-card__text"><strong>{name}</strong><small>{detail}</small></div>
      <span className="runtime-card__state">
        {status === 'ready' ? <CheckCircle2 /> : status === 'offline' ? <XCircle /> : null}
        {status === 'unchecked' ? 'Not checked' : status}
      </span>
    </article>
  )
}

function StartCommands({ status }: { status: RuntimeWorkloadStatus }) {
  const missing = [
    status.controlPlane !== 'ready' && { key: 'api', label: 'API', command: START_COMMANDS.api },
    status.mcpServer !== 'ready' && { key: 'mcp', label: 'MCP server (start this before the agent)', command: START_COMMANDS.mcp },
    status.agent !== 'ready' && { key: 'agent', label: 'AI agent', command: START_COMMANDS.agent },
  ].filter((item): item is { key: string; label: string; command: string } => Boolean(item))
  if (missing.length === 0) return null
  const workloadsOnly = status.controlPlane === 'ready'
  return (
    <div className="start-commands" aria-label="How to start the offline services">
      <div className="start-commands__header">
        <Terminal aria-hidden="true" />
        <div>
          <strong>{missing.length === 1 ? 'Start the offline service' : `Start the ${missing.length} offline services`}</strong>
          <small>Run each command in its own terminal from the project folder, then select <em>Check services</em>.</small>
        </div>
      </div>
      <ol className="command-list">
        {missing.map((item) => (
          <li key={item.key}>
            <span className="command-list__label">{item.label}</span>
            <div className="command"><code>{item.command}</code><CopyButton value={item.command} label={`${item.label} start command`} /></div>
          </li>
        ))}
      </ol>
      {workloadsOnly && (
        <p className="start-commands__alt">
          Prefer Docker? <code>{START_COMMANDS.docker}</code> <CopyButton value={START_COMMANDS.docker} label="Docker start command" />
        </p>
      )}
    </div>
  )
}

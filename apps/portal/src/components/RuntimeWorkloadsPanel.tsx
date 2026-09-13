import { Bot, CheckCircle2, CloudCog, LoaderCircle, Play, ServerCog, XCircle } from 'lucide-react'
import { useState } from 'react'
import type { ReactNode } from 'react'
import { ApiError, getRuntimeWorkloadStatus, runRuntimeAgentDemo } from '../api'
import type { AgentRunResult, RuntimeWorkloadStatus } from '../types'

const EMPTY_STATUS: RuntimeWorkloadStatus = {
  controlPlane: 'offline',
  agent: 'offline',
  mcpServer: 'offline',
  agentEngine: null,
  mcpProtocol: null,
  mcpTools: [],
}

export function RuntimeWorkloadsPanel() {
  const [status, setStatus] = useState<RuntimeWorkloadStatus>(EMPTY_STATUS)
  const [checked, setChecked] = useState(false)
  const [loading, setLoading] = useState<'check' | 'run' | null>(null)
  const [result, setResult] = useState<AgentRunResult | null>(null)
  const [error, setError] = useState<string | null>(null)

  async function check() {
    setLoading('check')
    setError(null)
    try {
      setStatus(await getRuntimeWorkloadStatus())
      setChecked(true)
    } finally {
      setLoading(null)
    }
  }

  async function run() {
    setLoading('run')
    setError(null)
    try {
      const nextStatus = await getRuntimeWorkloadStatus()
      setStatus(nextStatus)
      setChecked(true)
      if (nextStatus.agent !== 'ready' || nextStatus.mcpServer !== 'ready') {
        throw new ApiError(
          'Start the optional workloads profile before running the agent-to-MCP demonstration.',
          503,
        )
      }
      setResult(await runRuntimeAgentDemo())
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'The runtime demonstration failed.')
    } finally {
      setLoading(null)
    }
  }

  return (
    <section className="panel runtime-panel" aria-labelledby="runtime-title">
      <div className="runtime-heading">
        <div>
          <p className="eyebrow">Live workload lab</p>
          <h2 id="runtime-title">Three real processes, one verified interaction</h2>
          <p>
            Check the control-plane API, bounded release-advisor agent and Streamable HTTP
            MCP server, then watch the agent discover and call a read-only MCP tool.
          </p>
        </div>
        <div className="runtime-actions">
          <button className="button button--secondary" disabled={loading !== null} onClick={() => void check()}>
            {loading === 'check' ? <LoaderCircle className="spin" /> : <CloudCog />}
            Check services
          </button>
          <button className="button button--primary" disabled={loading !== null} onClick={() => void run()}>
            {loading === 'run' ? <LoaderCircle className="spin" /> : <Play />}
            Run agent + MCP
          </button>
        </div>
      </div>

      <div className="runtime-grid" aria-live="polite">
        <RuntimeCard
          icon={<CloudCog />}
          name="Cloud API"
          detail="VeriDeploy control plane"
          status={checked ? status.controlPlane : 'unchecked'}
        />
        <RuntimeCard
          icon={<Bot />}
          name="AI agent"
          detail={status.agentEngine ?? 'Bounded release advisor'}
          status={checked ? status.agent : 'unchecked'}
        />
        <RuntimeCard
          icon={<ServerCog />}
          name="MCP server"
          detail={status.mcpProtocol ? `Protocol ${status.mcpProtocol}` : 'Release-safety tools'}
          status={checked ? status.mcpServer : 'unchecked'}
        />
      </div>

      {error && <p className="runtime-error" role="alert"><XCircle />{error}</p>}
      {result && (
        <div className="agent-result" aria-label="Agent to MCP result">
          <div>
            <span className="result-label">Agent answer</span>
            <strong>{result.answer}</strong>
          </div>
          <dl>
            <div><dt>MCP protocol</dt><dd>{result.mcp_protocol}</dd></div>
            <div><dt>Tool called</dt><dd>{result.tool_called}</dd></div>
            <div><dt>Recommendation</dt><dd>{result.tool_result.recommendation ?? 'Explained'}</dd></div>
            <div><dt>Agent engine</dt><dd>{result.engine}</dd></div>
          </dl>
          <ol className="agent-trace" aria-label="Agent execution trace">
            {result.trace.map((item) => <li key={item.step}><span>{item.step}</span><div><strong>{item.action}</strong><small>{item.detail}</small></div></li>)}
          </ol>
        </div>
      )}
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
      <span className="runtime-card-icon">{icon}</span>
      <div><strong>{name}</strong><small>{detail}</small></div>
      <span className="runtime-state">
        {status === 'ready' ? <CheckCircle2 /> : status === 'offline' ? <XCircle /> : null}
        {status === 'unchecked' ? 'Not checked' : status}
      </span>
    </article>
  )
}

import { Bot, CheckCircle2, KeyRound, ServerCog, ShieldCheck, Wrench } from 'lucide-react'
import type { Workload } from '../types'

function text(value: unknown, fallback = 'Not declared') {
  return typeof value === 'string' && value ? value : fallback
}

export function WorkloadProfilePanel({ workload }: { workload: Workload }) {
  const profile = workload.profile
  const tools = Array.isArray(profile.tools) ? profile.tools : []
  const toolLabel = `${tools.length} declared tool${tools.length === 1 ? '' : 's'}`
  const isAgent = workload.workload_type === 'ai_agent'
  const isMcp = workload.workload_type === 'mcp_server'
  const kind = isAgent ? 'AI agent' : isMcp ? 'MCP server' : 'Application'
  const Icon = isAgent ? Bot : isMcp ? ServerCog : ShieldCheck
  const identity = isAgent
    ? `${text(profile.model_provider)} / ${text(profile.model_id)}`
    : isMcp
      ? `Protocol ${text(profile.protocol_version)}`
      : text(profile.service_account)

  return (
    <section className="card workload-profile" aria-labelledby="workload-profile-title">
      <div className="card__header">
        <div>
          <h2 id="workload-profile-title">{workload.name}</h2>
          <p>What this workload is allowed to do</p>
        </div>
        <span className={`pill pill--${isAgent ? 'agent' : isMcp ? 'mcp' : 'neutral'}`}><Icon aria-hidden="true" /> {kind}</span>
      </div>
      <div className="card__body">
        <dl className="detail-list">
          <div><dt>Runs as</dt><dd>{identity}</dd></div>
          <div><dt>Capabilities</dt><dd>{isAgent || isMcp ? toolLabel : 'Web service'}</dd></div>
          <div><dt>Profile version</dt><dd>v{text(profile.profile_version, '1')}</dd></div>
        </dl>
        <ul className="guardrail-list" aria-label={`${kind} safety checks`}>
          {(isAgent || isMcp) && (
            <li><Wrench aria-hidden="true" /><span><strong>Tools are declared up front</strong><small>Each tool's purpose, access and permissions are checked by policy.</small></span></li>
          )}
          {isAgent && (
            <li><CheckCircle2 aria-hidden="true" /><span><strong>Risky actions need a person</strong><small>The agent cannot write or execute anything without human approval.</small></span></li>
          )}
          {isMcp && (
            <li><KeyRound aria-hidden="true" /><span><strong>Sign-in is locked to this server</strong><small>Tokens, consent and the task they were issued for are all checked.</small></span></li>
          )}
          {!isAgent && !isMcp && (
            <li><ShieldCheck aria-hidden="true" /><span><strong>Named service account</strong><small>Runs with its own identity, health checks and sign-in required.</small></span></li>
          )}
        </ul>
      </div>
    </section>
  )
}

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
    <section className="panel workload-profile" aria-labelledby="workload-profile-title">
      <div className="panel-heading">
        <div>
          <p className="eyebrow">Workload security contract</p>
          <h2 id="workload-profile-title">{workload.name}</h2>
        </div>
        <span className="workload-kind"><Icon aria-hidden="true" /> {kind}</span>
      </div>
      <div className="profile-summary">
        <div><span>Runtime identity</span><strong>{identity}</strong></div>
        <div><span>Capability surface</span><strong>{isAgent || isMcp ? toolLabel : 'HTTP service'}</strong></div>
        <div><span>Profile version</span><strong>v{text(profile.profile_version, '1')}</strong></div>
      </div>
      <ul className="guardrail-list" aria-label={`${kind} release guardrails`}>
        {(isAgent || isMcp) && (
          <li><Wrench aria-hidden="true" /><span><strong>Tools are explicit</strong><small>Name, purpose, access and scopes are policy inputs.</small></span></li>
        )}
        {isAgent && (
          <li><CheckCircle2 aria-hidden="true" /><span><strong>High-impact approval</strong><small>Write and execute actions cannot silently bypass a person.</small></span></li>
        )}
        {isMcp && (
          <li><KeyRound aria-hidden="true" /><span><strong>Bound authorization</strong><small>Audience, issuer, consent and task context are checked.</small></span></li>
        )}
        {!isAgent && !isMcp && (
          <li><ShieldCheck aria-hidden="true" /><span><strong>Service identity</strong><small>Health, authentication and least-privilege identity stay declared.</small></span></li>
        )}
      </ul>
    </section>
  )
}

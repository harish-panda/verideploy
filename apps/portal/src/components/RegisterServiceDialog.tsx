import { LoaderCircle, Plus, Trash2, TriangleAlert, XCircle } from 'lucide-react'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { ApiError, configureMonitoring, createProject, createWorkload } from '../api'
import { blankTool, buildMonitoring, buildProfile, emptyDraft, policyWarnings, toSlug } from '../serviceProfile'
import type { RegisteredService, ServiceDraft, ToolDraft, WorkloadType } from '../serviceProfile'
import type { Team, TenantContext } from '../types'
import { Modal, RadioCards, Select } from './ui'

const TYPES: { value: WorkloadType; label: string; description: string }[] = [
  { value: 'application', label: 'Application', description: 'A web service, API or worker.' },
  { value: 'ai_agent', label: 'AI agent', description: 'Calls a model and uses declared tools.' },
  { value: 'mcp_server', label: 'MCP server', description: 'Offers tools to AI agents over MCP.' },
]

/**
 * Registers a service: its project (repository and owning team) and its workload profile, which
 * the release policy checks. Monitoring is optional and can be set up later on the service page.
 */
export function RegisterServiceDialog({ context, teams, defaultTeamId = '', onClose, onRegistered }: { context: TenantContext; teams: Team[]; defaultTeamId?: string; onClose: () => void; onRegistered: (service: RegisteredService) => void }) {
  // Developers can only register services for their own teams; admins for any team.
  const choices = context.role === 'developer' ? teams.filter((team) => team.my_team_role !== null) : teams
  const [draft, setDraft] = useState<ServiceDraft>(() => emptyDraft(defaultTeamId || (context.role === 'developer' ? choices[0]?.id ?? '' : '')))
  const [slugEdited, setSlugEdited] = useState(false)
  const [projectId, setProjectId] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const update = <K extends keyof ServiceDraft>(key: K, value: ServiceDraft[K]) => setDraft((current) => ({ ...current, [key]: value }))
  const updateIn = <K extends 'app' | 'agent' | 'mcp' | 'monitor'>(key: K, changes: Partial<ServiceDraft[K]>) =>
    setDraft((current) => ({ ...current, [key]: { ...current[key], ...changes } }))
  const updateTool = (index: number, changes: Partial<ToolDraft>) =>
    setDraft((current) => ({ ...current, tools: current.tools.map((tool, position) => (position === index ? { ...tool, ...changes } : tool)) }))
  const warnings = policyWarnings(draft)

  async function submit(event: FormEvent) {
    event.preventDefault()
    setSaving(true)
    setError(null)
    let project = projectId
    try {
      if (!project) {
        const created = await createProject(context, { slug: draft.slug, name: draft.name.trim(), repository_url: draft.repositoryUrl.trim(), team_id: draft.teamId || null })
        project = created.id
        setProjectId(project)
      }
      const workload = await createWorkload(context, project, { name: draft.name.trim(), workload_type: draft.type, profile: buildProfile(draft) })
      const monitoring = buildMonitoring(draft)
      let monitoringError: string | null = null
      if (monitoring) {
        try {
          await configureMonitoring(context, workload.id, monitoring)
        } catch (reason) {
          monitoringError = reason instanceof ApiError ? reason.message : 'Monitoring could not be set up.'
        }
      }
      onRegistered({ name: workload.name, workloadId: workload.id, monitored: monitoring !== null && monitoringError === null, monitoringError })
    } catch (reason) {
      const message = reason instanceof ApiError ? reason.message : 'The service could not be registered.'
      // The project is kept and reused, so fixing the settings and submitting again finishes the job.
      setError(project ? `The project was created, but the service was not: ${message}` : message)
      setSaving(false)
    }
  }

  const agentic = draft.type !== 'application'
  return (
    <Modal
      wide
      title="Register a service"
      description="Its releases then come from CI, and every release is checked against the settings below."
      onClose={onClose}
      footer={<>
        <button type="button" className="button button--secondary" onClick={onClose}>Cancel</button>
        <button type="submit" form="register-service-form" className="button button--primary" disabled={saving}>{saving ? <LoaderCircle className="spin" /> : <Plus />} {saving ? 'Registering…' : 'Register service'}</button>
      </>}
    >
      <form id="register-service-form" className="form-stack" onSubmit={(event) => void submit(event)}>
        {error && <p className="inline-alert inline-alert--danger" role="alert"><XCircle aria-hidden="true" />{error}</p>}
        <fieldset className="plain-fieldset form-stack" disabled={projectId !== null}>
          <div className="field-row">
            <div className="field"><label htmlFor="service-name">Service name</label><input id="service-name" value={draft.name} onChange={(event) => { update('name', event.target.value); if (!slugEdited) update('slug', toSlug(event.target.value)) }} minLength={2} maxLength={120} required /></div>
            <div className="field">
              <label htmlFor="service-slug">Short name</label>
              <input id="service-slug" value={draft.slug} onChange={(event) => { setSlugEdited(true); update('slug', event.target.value) }} pattern="[a-z0-9][a-z0-9\-]{1,62}" title="Lowercase letters, numbers and hyphens" required />
            </div>
          </div>
          <div className="field-row">
            <div className="field">
              <label htmlFor="service-team">Owning team</label>
              <Select id="service-team" value={draft.teamId} onChange={(value) => update('teamId', value)}>
                <option value="">Shared (no owning team)</option>
                {choices.map((team) => <option key={team.id} value={team.id}>{team.name}</option>)}
              </Select>
            </div>
            <div className="field"><label htmlFor="service-repo">Repository URL</label><input id="service-repo" type="url" value={draft.repositoryUrl} onChange={(event) => update('repositoryUrl', event.target.value)} placeholder="https://github.com/your-org/your-service" minLength={8} maxLength={500} required /></div>
          </div>
        </fieldset>

        <RadioCards<WorkloadType> name="service-type" legend="Type" options={TYPES} value={draft.type} onChange={(value) => update('type', value)} />

        {draft.type === 'application' && (
          <fieldset className="plain-fieldset form-stack">
            <legend className="fieldset-title">Application settings</legend>
            <div className="field-row field-row--three">
              <div className="field"><label htmlFor="app-environment">Environment</label><input id="app-environment" value={draft.app.environment} onChange={(event) => updateIn('app', { environment: event.target.value })} pattern="[a-z][a-z0-9\-]{1,39}" required /></div>
              <div className="field"><label htmlFor="app-account">Service account</label><input id="app-account" value={draft.app.serviceAccount} onChange={(event) => updateIn('app', { serviceAccount: event.target.value })} placeholder={draft.slug || 'checkout-api'} pattern="[a-z][a-z0-9\-]{1,62}" /></div>
              <div className="field"><label htmlFor="app-health">Health check path</label><input id="app-health" value={draft.app.healthCheckPath} onChange={(event) => updateIn('app', { healthCheckPath: event.target.value })} pattern="/[a-zA-Z0-9/_\-]*" /></div>
            </div>
            <label className="checkbox"><input type="checkbox" checked={draft.app.publicAccess} onChange={(event) => updateIn('app', { publicAccess: event.target.checked })} /> Reachable from the public internet</label>
            <label className="checkbox"><input type="checkbox" checked={draft.app.authenticationRequired} onChange={(event) => updateIn('app', { authenticationRequired: event.target.checked })} /> Requires sign-in</label>
          </fieldset>
        )}

        {draft.type === 'ai_agent' && (
          <fieldset className="plain-fieldset form-stack">
            <legend className="fieldset-title">Agent settings</legend>
            <div className="field-row">
              <div className="field"><label htmlFor="agent-provider">Model provider</label><input id="agent-provider" value={draft.agent.modelProvider} onChange={(event) => updateIn('agent', { modelProvider: event.target.value })} placeholder="OpenAI-compatible" minLength={2} maxLength={80} required /></div>
              <div className="field"><label htmlFor="agent-model">Model</label><input id="agent-model" value={draft.agent.modelId} onChange={(event) => updateIn('agent', { modelId: event.target.value })} minLength={2} maxLength={120} required /></div>
            </div>
            <div className="field"><label htmlFor="agent-capabilities">Capabilities</label><input id="agent-capabilities" value={draft.agent.capabilities} onChange={(event) => updateIn('agent', { capabilities: event.target.value })} placeholder="order-status, refund-triage" aria-describedby="agent-capabilities-hint" required /><p className="field__hint" id="agent-capabilities-hint">Separate with commas.</p></div>
            <div className="field-row field-row--three">
              <div className="field">
                <label htmlFor="agent-classification">Data it handles</label>
                <Select id="agent-classification" value={draft.agent.dataClassification} onChange={(value) => updateIn('agent', { dataClassification: value as ServiceDraft['agent']['dataClassification'] })}>
                  <option value="public">Public</option><option value="internal">Internal</option><option value="confidential">Confidential</option><option value="restricted">Restricted</option>
                </Select>
              </div>
              <div className="field">
                <label htmlFor="agent-memory">Memory</label>
                <Select id="agent-memory" value={draft.agent.memory} onChange={(value) => updateIn('agent', { memory: value as ServiceDraft['agent']['memory'] })}>
                  <option value="none">None</option><option value="session">This session only</option><option value="persistent">Kept between sessions</option>
                </Select>
              </div>
              <div className="field"><label htmlFor="agent-retention">Keep memory for (days)</label><input id="agent-retention" type="number" min={1} max={365} value={draft.agent.retentionDays} onChange={(event) => updateIn('agent', { retentionDays: Number(event.target.value) })} /></div>
            </div>
            {draft.agent.memory === 'persistent' && <label className="checkbox"><input type="checkbox" checked={draft.agent.memoryEncrypted} onChange={(event) => updateIn('agent', { memoryEncrypted: event.target.checked })} /> Memory is encrypted</label>}
            <label className="checkbox"><input type="checkbox" checked={draft.agent.telemetry} onChange={(event) => updateIn('agent', { telemetry: event.target.checked })} /> Records every tool call (telemetry)</label>
          </fieldset>
        )}

        {draft.type === 'mcp_server' && (
          <fieldset className="plain-fieldset form-stack">
            <legend className="fieldset-title">MCP server settings</legend>
            <div className="field-row">
              <div className="field">
                <label htmlFor="mcp-transport">Transport</label>
                <Select id="mcp-transport" value={draft.mcp.transport} onChange={(value) => updateIn('mcp', { transport: value as ServiceDraft['mcp']['transport'] })}>
                  <option value="streamable_http">Remote (Streamable HTTP)</option><option value="stdio">Local process (stdio)</option>
                </Select>
              </div>
              <div className="field">
                <label htmlFor="mcp-auth">Sign-in</label>
                <Select id="mcp-auth" value={draft.mcp.authMethod} onChange={(value) => updateIn('mcp', { authMethod: value as ServiceDraft['mcp']['authMethod'] })}>
                  <option value="oauth2">OAuth 2</option><option value="none">None</option>
                </Select>
              </div>
            </div>
            {draft.mcp.transport === 'streamable_http' && <div className="field"><label htmlFor="mcp-endpoint">Endpoint</label><input id="mcp-endpoint" type="url" value={draft.mcp.endpoint} onChange={(event) => updateIn('mcp', { endpoint: event.target.value })} placeholder="https://mcp.example.com/mcp" pattern="https://.+" title="Remote MCP endpoints must use HTTPS" required /></div>}
            <div className="field"><label htmlFor="mcp-scopes">Resource scopes</label><input id="mcp-scopes" value={draft.mcp.resourceScopes} onChange={(event) => updateIn('mcp', { resourceScopes: event.target.value })} placeholder="orders:read" aria-describedby="mcp-scopes-hint" /><p className="field__hint" id="mcp-scopes-hint">Separate with commas.</p></div>
            <div className="check-grid">
              <label className="checkbox"><input type="checkbox" checked={draft.mcp.audienceValidation} onChange={(event) => updateIn('mcp', { audienceValidation: event.target.checked })} /> Checks the token audience</label>
              <label className="checkbox"><input type="checkbox" checked={draft.mcp.issuerValidation} onChange={(event) => updateIn('mcp', { issuerValidation: event.target.checked })} /> Checks the token issuer</label>
              <label className="checkbox"><input type="checkbox" checked={draft.mcp.userConsent} onChange={(event) => updateIn('mcp', { userConsent: event.target.checked })} /> Asks the user before tool calls</label>
              <label className="checkbox"><input type="checkbox" checked={draft.mcp.taskBinding} onChange={(event) => updateIn('mcp', { taskBinding: event.target.checked })} /> Binds tasks to the caller</label>
              <label className="checkbox"><input type="checkbox" checked={draft.mcp.tokenPassthrough} onChange={(event) => updateIn('mcp', { tokenPassthrough: event.target.checked })} /> Forwards the caller’s token (passthrough)</label>
              <label className="checkbox"><input type="checkbox" checked={draft.mcp.telemetry} onChange={(event) => updateIn('mcp', { telemetry: event.target.checked })} /> Records every tool call (telemetry)</label>
            </div>
          </fieldset>
        )}

        {agentic && (
          <fieldset className="plain-fieldset form-stack">
            <legend className="fieldset-title">Tools</legend>
            {draft.tools.map((tool, index) => (
              <div className="tool-row" key={index} role="group" aria-label={`Tool ${index + 1}`}>
                <div className="field-row field-row--three">
                  <div className="field"><label htmlFor={`tool-${index}-name`}>Name</label><input id={`tool-${index}-name`} value={tool.name} onChange={(event) => updateTool(index, { name: event.target.value })} placeholder="lookup_order" pattern="[a-zA-Z0-9][a-zA-Z0-9._\-]{1,79}" required /></div>
                  <div className="field">
                    <label htmlFor={`tool-${index}-access`}>Access</label>
                    <Select id={`tool-${index}-access`} value={tool.access} onChange={(value) => updateTool(index, { access: value as ToolDraft['access'] })}>
                      <option value="read">Read</option><option value="write">Write</option><option value="execute">Execute</option>
                    </Select>
                  </div>
                  <div className="field"><label htmlFor={`tool-${index}-scopes`}>Scopes</label><input id={`tool-${index}-scopes`} value={tool.scopes} onChange={(event) => updateTool(index, { scopes: event.target.value })} placeholder="orders:read" required /></div>
                </div>
                <div className="field"><label htmlFor={`tool-${index}-purpose`}>Purpose</label><input id={`tool-${index}-purpose`} value={tool.purpose} onChange={(event) => updateTool(index, { purpose: event.target.value })} placeholder="Read an order and its shipping state" minLength={5} maxLength={240} required /></div>
                <div className="tool-row__foot">
                  <label className="checkbox"><input type="checkbox" checked={tool.approval} onChange={(event) => updateTool(index, { approval: event.target.checked })} /> A person must approve each call</label>
                  {draft.tools.length > 1 && <button type="button" className="button button--ghost button--sm" onClick={() => update('tools', draft.tools.filter((_, position) => position !== index))} aria-label={`Remove tool ${index + 1}`}><Trash2 /> Remove</button>}
                </div>
              </div>
            ))}
            <div><button type="button" className="button button--secondary button--sm" onClick={() => update('tools', [...draft.tools, blankTool()])}><Plus /> Add tool</button></div>
          </fieldset>
        )}

        <div aria-live="polite">
          {warnings.length > 0 && (
            <div className="inline-alert inline-alert--warning" role="note">
              <TriangleAlert aria-hidden="true" />
              <div><strong>Releases of this service will be blocked</strong><ul className="warning-list">{warnings.map((warning) => <li key={warning}>{warning}</li>)}</ul></div>
            </div>
          )}
        </div>

        <fieldset className="plain-fieldset form-stack">
          <label className="checkbox"><input type="checkbox" checked={draft.monitor.enabled} onChange={(event) => updateIn('monitor', { enabled: event.target.checked })} /> Monitor this service</label>
          {draft.monitor.enabled && (
            <>
              <div className="field-row">
                <div className="field"><label htmlFor="monitor-health">Health URL</label><input id="monitor-health" type="url" value={draft.monitor.healthUrl} onChange={(event) => updateIn('monitor', { healthUrl: event.target.value })} placeholder="http://checkout.internal:8080/health/ready" /></div>
                <div className="field"><label htmlFor="monitor-metrics">Metrics URL</label><input id="monitor-metrics" type="url" value={draft.monitor.metricsUrl} onChange={(event) => updateIn('monitor', { metricsUrl: event.target.value })} placeholder="http://checkout.internal:8080/metrics" /></div>
              </div>
              <p className="field__hint">Only hosts your platform operator allows can be checked. Leave both empty if the service pushes its measurements instead.</p>
              <div className="field-row field-row--three">
                <div className="field"><label htmlFor="monitor-availability">Availability objective (%)</label><input id="monitor-availability" type="number" min={50} max={99.999} step={0.001} value={draft.monitor.availability} onChange={(event) => updateIn('monitor', { availability: Number(event.target.value) })} /></div>
                <div className="field"><label htmlFor="monitor-p95">p95 latency objective (ms)</label><input id="monitor-p95" type="number" min={10} max={60000} value={draft.monitor.p95} onChange={(event) => updateIn('monitor', { p95: Number(event.target.value) })} /></div>
                <div className="field"><label htmlFor="monitor-errors">Error rate objective (%)</label><input id="monitor-errors" type="number" min={0.01} max={50} step={0.01} value={draft.monitor.errorRate} onChange={(event) => updateIn('monitor', { errorRate: Number(event.target.value) })} /></div>
              </div>
            </>
          )}
        </fieldset>
      </form>
    </Modal>
  )
}

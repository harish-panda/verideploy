import { Bot, KeyRound, LoaderCircle, ShieldAlert, ShieldCheck, Sparkles, XCircle } from 'lucide-react'
import { useEffect, useState } from 'react'
import { ApiError, askAgentLive, listReleases } from '../api'
import { shortDigest } from '../format'
import type { AgentRunResult, McpToken, ReleaseListItem, TenantContext } from '../types'
import { Select } from './ui'

/** Ask the agent about this organization's real releases through the MCP server (ADR 0030). */
export function LiveAgentPanel({ context }: { context: TenantContext }) {
  const [releases, setReleases] = useState<ReleaseListItem[] | null>(null)
  const [releaseId, setReleaseId] = useState('')
  const [busy, setBusy] = useState<'release' | 'attention' | null>(null)
  const [answer, setAnswer] = useState<{ result: AgentRunResult; token: McpToken } | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    listReleases(context, { limit: 10 })
      .then((page) => {
        setReleases(page.items)
        setReleaseId(page.items[0]?.id ?? '')
      })
      .catch(() => setReleases([]))
  }, [context])

  async function ask(kind: 'release' | 'attention') {
    setBusy(kind)
    setError(null)
    try {
      setAnswer(kind === 'release'
        ? await askAgentLive(context, { release_id: releaseId }, 'What is the state of this release and what should happen next?')
        : await askAgentLive(context, { needs_attention: true }, 'Which releases need attention right now?'))
    } catch (reason) {
      setAnswer(null)
      setError(reason instanceof ApiError ? reason.message : 'The agent could not answer. Check that the agent and MCP server are running.')
    } finally {
      setBusy(null)
    }
  }

  const safety = answer?.result.safety
  return (
    <section className="card" aria-labelledby="live-agent-title">
      <div className="card__header">
        <div>
          <h2 id="live-agent-title">Ask about your releases</h2>
          <p>The agent reads live decisions through the MCP server. It never sees your session token and can only use read-only tools.</p>
        </div>
        <Sparkles className="muted-icon" aria-hidden="true" />
      </div>
      <div className="card__body form-stack">
        <div className="live-agent__controls">
          <label className="compare-picker">
            <span>Release</span>
            <Select value={releaseId} onChange={setReleaseId} label="Release to ask about">
              {releases === null && <option value="">Loading…</option>}
              {releases?.length === 0 && <option value="">No releases yet</option>}
              {releases?.map((item) => <option key={item.id} value={item.id}>{item.workload_name} · {shortDigest(item.artifact_digest)} · {item.state.replace('_', ' ')}</option>)}
            </Select>
          </label>
          <button type="button" className="button button--primary" disabled={!releaseId || busy !== null} onClick={() => void ask('release')}>{busy === 'release' ? <LoaderCircle className="spin" /> : <Bot />} Explain this release</button>
          <button type="button" className="button button--secondary" disabled={busy !== null} onClick={() => void ask('attention')}>{busy === 'attention' ? <LoaderCircle className="spin" /> : <Bot />} What needs attention?</button>
        </div>
        {error && <p className="inline-alert inline-alert--danger" role="alert"><XCircle aria-hidden="true" />{error}</p>}
        {answer && (
          <section className="agent-result" aria-label="Live agent answer">
            <div className="agent-result__answer">
              <span className="overline">Agent answer · {answer.result.tool_called}</span>
              <p>{answer.result.answer}</p>
            </div>
            <p className="muted small"><KeyRound aria-hidden="true" className="inline-icon" /> Used a token for <code className="code-chip">{answer.token.audience}</code> with scopes {answer.token.scope}; the MCP server exchanged it for its own read-only token.</p>
            {safety && (
              <ul className="safety-list" aria-label="Safety checks">
                <li>{safety.injection_flags.length ? <ShieldAlert aria-hidden="true" /> : <ShieldCheck aria-hidden="true" />}{safety.injection_flags.length ? `${safety.injection_flags.length} possible prompt injection(s) found and treated as data: ${safety.injection_flags.map((flag) => `${flag.pattern} in ${flag.source}`).join('; ')}` : 'No prompt-injection patterns in the question or the tool result.'}</li>
                <li><ShieldCheck aria-hidden="true" />{safety.denied_tools.length ? `Refused tools: ${safety.denied_tools.join('; ')}` : 'Only allowlisted read-only tools were offered.'}</li>
                <li>{safety.output_guard === 'rejected' ? <ShieldAlert aria-hidden="true" /> : <ShieldCheck aria-hidden="true" />}{safety.output_guard === 'rejected' ? `Model answer discarded: ${safety.guard_reason}` : safety.output_guard === 'passed' ? 'The model answer matched the tool recommendation.' : 'Answered deterministically from the tool result.'}</li>
              </ul>
            )}
            <ol className="agent-trace" aria-label="Live agent trace">
              {answer.result.trace.map((item) => <li key={item.step}><strong>{item.action}</strong> {item.detail}</li>)}
            </ol>
          </section>
        )}
      </div>
    </section>
  )
}

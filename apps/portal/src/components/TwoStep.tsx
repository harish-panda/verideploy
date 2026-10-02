import { CheckCircle2, Copy, Download, KeyRound, LoaderCircle, LogOut, ShieldCheck, Smartphone, XCircle } from 'lucide-react'
import { lazy, Suspense, useCallback, useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { ApiError, disableMfa, enableMfa, getMfaStatus, getTenantControls, startMfaSetup, updateTenantControls } from '../api'
import type { MfaSetup, MfaStatus, TenantContext, TenantControls } from '../types'
import { Brand } from './Brand'
import { ConfirmDialog, Modal, SkeletonRows, Timestamp } from './ui'

const message = (reason: unknown, fallback: string) => (reason instanceof ApiError ? reason.message : fallback)

// The QR encoder is only needed while setting up, so it loads in its own chunk.
const QrCode = lazy(() => import('./QrCode'))

export function RecoveryCodes({ codes, account }: { codes: string[]; account: string }) {
  const [copied, setCopied] = useState(false)
  const text = `VeriDeploy recovery codes for ${account}\nEach code works once.\n\n${codes.join('\n')}\n`
  function download() {
    const url = URL.createObjectURL(new Blob([text], { type: 'text/plain' }))
    const link = document.createElement('a')
    link.href = url
    link.download = 'verideploy-recovery-codes.txt'
    link.click()
    window.setTimeout(() => URL.revokeObjectURL(url), 1000)
  }
  return (
    <div className="form-stack">
      <p className="inline-alert inline-alert--warning" role="note"><KeyRound aria-hidden="true" /><span><strong>Save these recovery codes now.</strong> Each one signs you in once if you lose your phone. They will not be shown again.</span></p>
      <ol className="recovery-codes" aria-label="Recovery codes">{codes.map((code) => <li key={code}><code>{code}</code></li>)}</ol>
      <div className="button-row">
        <button type="button" className="button button--secondary" onClick={() => { void navigator.clipboard?.writeText(text).then(() => setCopied(true)) }}><Copy /> {copied ? 'Copied' : 'Copy codes'}</button>
        <button type="button" className="button button--secondary" onClick={download}><Download /> Download</button>
      </div>
    </div>
  )
}

/**
 * Enrollment in three steps: add the account to an authenticator app, confirm one code, keep the
 * recovery codes. `onEnabled` receives the new session, which records the second step.
 */
export function MfaSetupPanel({ context, onEnabled, onDone }: { context: TenantContext; onEnabled: (next: TenantContext) => void; onDone: () => void }) {
  const [setup, setSetup] = useState<MfaSetup | null>(null)
  const [code, setCode] = useState('')
  const [codes, setCodes] = useState<string[] | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const begin = useCallback(async () => {
    setError(null)
    try {
      setSetup(await startMfaSetup(context))
    } catch (reason) {
      setError(message(reason, 'Two-step sign-in could not be started.'))
    }
  }, [context])

  // Start once per panel, even when development mode runs effects twice; the server also keeps a
  // pending secret, so a repeated start shows the same QR code.
  const started = useRef(false)
  useEffect(() => {
    if (started.current) return
    started.current = true
    // Starting the setup is the external synchronization this panel exists for.
    void begin()
    // The new session after enabling must not restart setup.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  async function confirm(event: FormEvent) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      const result = await enableMfa(context, code.trim())
      setCodes(result.recoveryCodes)
      onEnabled(result.context)
    } catch (reason) {
      setError(message(reason, 'The code could not be checked.'))
      setCode('')
    } finally {
      setBusy(false)
    }
  }

  if (codes) {
    return (
      <div className="form-stack">
        <p className="inline-alert inline-alert--success" role="status"><CheckCircle2 aria-hidden="true" />Two-step sign-in is on. Next time you sign in, VeriDeploy asks for a code from your app.</p>
        <RecoveryCodes codes={codes} account={context.actor} />
        <div><button type="button" className="button button--primary" onClick={onDone}>I saved my codes</button></div>
      </div>
    )
  }
  if (!setup) {
    return error
      ? <p className="inline-alert inline-alert--danger" role="alert"><XCircle aria-hidden="true" />{error} <button type="button" className="text-button" onClick={() => void begin()}>Retry</button></p>
      : <SkeletonRows rows={3} label="Preparing two-step sign-in" />
  }
  return (
    <form className="mfa-setup" onSubmit={(event) => void confirm(event)}>
      <div className="mfa-setup__qr">
        <Suspense fallback={<div className="qr-code qr-code--loading" aria-hidden="true" />}>
          <QrCode value={setup.otpauth_uri} label={`QR code for ${setup.account}`} />
        </Suspense>
      </div>
      <div className="form-stack">
        <ol className="mfa-steps">
          <li>Open an authenticator app such as Google Authenticator, Microsoft Authenticator or 1Password.</li>
          <li>Scan the QR code, or enter this key: <code className="mfa-key">{setup.secret.match(/.{1,4}/g)?.join(' ')}</code></li>
          <li>Enter the 6-digit code the app shows for <strong>{setup.issuer}</strong>.</li>
        </ol>
        {error && <p className="inline-alert inline-alert--danger" role="alert"><XCircle aria-hidden="true" />{error}</p>}
        <div className="field">
          <label htmlFor="mfa-setup-code">6-digit code</label>
          <input id="mfa-setup-code" className="code-input" inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{6}" maxLength={6} value={code} onChange={(event) => setCode(event.target.value.replace(/\D/g, ''))} required />
        </div>
        <div><button className="button button--primary" disabled={busy || code.length !== 6}>{busy ? <LoaderCircle className="spin" /> : <ShieldCheck />} Turn on two-step sign-in</button></div>
      </div>
    </form>
  )
}

/** Shown instead of the portal when the organization requires two-step sign-in and it is not set up. */
export function MfaEnrollmentGate({ context, onEnabled, onEnrolled, onSignOut }: { context: TenantContext; onEnabled: (next: TenantContext) => void; onEnrolled: () => void; onSignOut: () => void }) {
  return (
    <div className="auth auth--single">
      <main className="auth__panel">
        <div className="auth__top">
          <Brand size="lg" />
          <button type="button" className="button button--ghost" onClick={onSignOut}><LogOut /> Sign out</button>
        </div>
        <div className="auth__form-wrap auth__form-wrap--wide">
          <h1>Set up two-step sign-in</h1>
          <p className="auth__lede">{context.name} requires a code from an authenticator app each time you sign in. It takes about a minute.</p>
          <MfaSetupPanel context={context} onEnabled={onEnabled} onDone={onEnrolled} />
        </div>
      </main>
    </div>
  )
}

/** The signed-in member's own two-step sign-in, on the Settings page. */
export function TwoStepSettings({ context, onSessionChange }: { context: TenantContext; onSessionChange: (next: TenantContext) => void }) {
  const [status, setStatus] = useState<MfaStatus | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [setting, setSetting] = useState(false)
  const [disabling, setDisabling] = useState(false)

  const load = useCallback(async () => {
    setError(null)
    try {
      setStatus(await getMfaStatus(context))
    } catch (reason) {
      setError(message(reason, 'Two-step sign-in status could not be loaded.'))
    }
  }, [context])

  useEffect(() => {
    // Fetching server state is the intended external synchronization for this card.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void load()
  }, [load])

  // Only password members can use it; service identities and development headers cannot.
  if (error && !status) {
    return (
      <section className="card" aria-labelledby="two-step-title">
        <div className="card__header"><div><h2 id="two-step-title">Two-step sign-in</h2><p>A code from your phone as well as your password.</p></div><Smartphone className="muted-icon" aria-hidden="true" /></div>
        <div className="card__body"><p className="inline-alert inline-alert--danger" role="alert"><XCircle aria-hidden="true" />{error} <button className="text-button" onClick={() => void load()}>Retry</button></p></div>
      </section>
    )
  }
  return (
    <section className="card" aria-labelledby="two-step-title">
      <div className="card__header"><div><h2 id="two-step-title">Two-step sign-in</h2><p>A code from your phone as well as your password, so a stolen password is not enough.</p></div><Smartphone className="muted-icon" aria-hidden="true" /></div>
      <div className="card__body">
        {status === null ? <SkeletonRows rows={2} label="Loading two-step sign-in" /> : (
          <div className="setting-row">
            <div>
              <strong>{status.enabled ? 'On' : 'Off'}</strong>
              <p className="muted">
                {status.enabled
                  ? <>Turned on <Timestamp value={status.enabled_at!} />. {status.recovery_codes_remaining} of 10 recovery codes left{status.recovery_codes_remaining <= 3 ? ', so ask an admin to reset it and set it up again soon' : ''}.</>
                  : 'Anyone with your password can sign in as you.'}
                {status.required_by_organization && ' Your organization requires it.'}
              </p>
            </div>
            {status.enabled
              ? <button type="button" className="button button--secondary" disabled={status.required_by_organization} title={status.required_by_organization ? 'Required by your organization' : undefined} onClick={() => setDisabling(true)}>Turn off</button>
              : <button type="button" className="button button--primary" onClick={() => setSetting(true)}><ShieldCheck /> Set up</button>}
          </div>
        )}
      </div>
      {setting && (
        <Modal wide title="Set up two-step sign-in" onClose={() => { setSetting(false); void load() }}>
          {/* The old session stops working the moment the second step is on, so swap it at once. */}
          <MfaSetupPanel context={context} onEnabled={onSessionChange} onDone={() => { setSetting(false); void load() }} />
        </Modal>
      )}
      {disabling && <DisableDialog context={context} onClose={() => setDisabling(false)} onDone={() => { setDisabling(false); void load() }} />}
    </section>
  )
}

function DisableDialog({ context, onClose, onDone }: { context: TenantContext; onClose: () => void; onDone: () => void }) {
  const [password, setPassword] = useState('')
  const [code, setCode] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  async function submit(event: FormEvent) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      await disableMfa(context, password, code.trim())
      onDone()
    } catch (reason) {
      setError(message(reason, 'Two-step sign-in could not be turned off.'))
      setBusy(false)
    }
  }
  return (
    <Modal
      title="Turn off two-step sign-in?"
      onClose={onClose}
      footer={<>
        <button type="button" className="button button--secondary" onClick={onClose}>Cancel</button>
        <button type="submit" form="mfa-disable-form" className="button button--danger" disabled={busy || !password || code.trim().length < 6}>{busy ? <LoaderCircle className="spin" /> : null}Turn off</button>
      </>}
    >
      <form id="mfa-disable-form" className="form-stack" onSubmit={(event) => void submit(event)}>
        {error && <p className="inline-alert inline-alert--danger" role="alert"><XCircle aria-hidden="true" />{error}</p>}
        <ul className="consequence-list" aria-label="What will happen">
          <li>Your password alone will sign you in again.</li>
          <li>Your recovery codes stop working.</li>
        </ul>
        <div className="field"><label htmlFor="mfa-disable-password">Password</label><input id="mfa-disable-password" type="password" autoComplete="current-password" value={password} onChange={(event) => setPassword(event.target.value)} required /></div>
        <div className="field"><label htmlFor="mfa-disable-code">Code from your app, or a recovery code</label><input id="mfa-disable-code" autoComplete="one-time-code" value={code} onChange={(event) => setCode(event.target.value)} maxLength={20} required /></div>
      </form>
    </Modal>
  )
}

/** The organization-wide policy; admins only. */
export function RequireMfaSetting({ context }: { context: TenantContext }) {
  const [controls, setControls] = useState<TenantControls | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [confirming, setConfirming] = useState(false)

  const load = useCallback(async () => {
    setError(null)
    try {
      setControls(await getTenantControls(context))
    } catch (reason) {
      setError(message(reason, 'Organization policy could not be loaded.'))
    }
  }, [context])

  useEffect(() => {
    // Fetching server state is the intended external synchronization for this card.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void load()
  }, [load])

  const required = controls?.require_mfa ?? false
  return (
    <section className="card" aria-labelledby="require-mfa-title">
      <div className="card__header"><div><h2 id="require-mfa-title">Two-step sign-in for everyone</h2><p>Whether every member must use a code from an authenticator app.</p></div><ShieldCheck className="muted-icon" aria-hidden="true" /></div>
      <div className="card__body">
        {error ? (
          <p className="inline-alert inline-alert--danger" role="alert"><XCircle aria-hidden="true" />{error} <button className="text-button" onClick={() => void load()}>Retry</button></p>
        ) : controls === null ? <SkeletonRows rows={2} label="Loading organization policy" /> : (
          <div className="setting-row">
            <div>
              <strong>{required ? 'Required for every member' : 'Each member decides'}</strong>
              <p className="muted">{required ? 'Members without it must set it up before they can do anything else. ISO 27001, PCI DSS and HIPAA expect this.' : 'Members can turn it on in their own settings. Compliance reports show this as a gap until it is required.'}</p>
            </div>
            <button type="button" role="switch" aria-checked={required} aria-label="Require two-step sign-in" className={`switch ${required ? 'is-on' : ''}`} onClick={() => setConfirming(true)}><span aria-hidden="true" /></button>
          </div>
        )}
      </div>
      {confirming && controls && (
        <ConfirmDialog
          title={required ? 'Stop requiring two-step sign-in?' : 'Require two-step sign-in?'}
          consequences={required ? [
            'Members who have it keep using it; others can sign in with a password alone.',
            'Compliance reports show authentication controls as at risk or failing again.',
          ] : [
            'Members without two-step sign-in must set it up at their next request, before anything else.',
            'Nobody can turn it off while it is required; an admin can still reset a member who lost their phone.',
            'You must already use it yourself.',
          ]}
          confirmLabel={required ? 'Stop requiring it' : 'Require it'}
          tone="primary"
          onClose={() => setConfirming(false)}
          onConfirm={async () => {
            setControls(await updateTenantControls(context, { require_mfa: !required }))
            setConfirming(false)
          }}
        />
      )}
    </section>
  )
}

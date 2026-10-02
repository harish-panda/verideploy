import { Activity, ArrowLeft, ArrowRight, CheckCircle2, Eye, EyeOff, Fingerprint, Info, KeyRound, LoaderCircle, Moon, ShieldCheck, ShieldX, Smartphone, Sun } from 'lucide-react'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { ApiError, signIn, verifyMfa } from '../api'
import type { SignInResult } from '../api'
import { Brand } from '../components/Brand'
import type { MfaChallenge, TenantContext } from '../types'

export function SignIn({ onComplete, theme, setTheme, notice }: { onComplete: (context: TenantContext, recoveryCodesRemaining: number | null) => void; theme: 'dark' | 'light'; setTheme: (theme: 'dark' | 'light') => void; notice?: string | null }) {
  const [organization, setOrganization] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  // The second step, when the member uses two-step sign-in (ADR 0033).
  const [challenge, setChallenge] = useState<MfaChallenge | null>(null)
  const [code, setCode] = useState('')
  const [useRecovery, setUseRecovery] = useState(false)

  function finish(result: SignInResult) {
    if (result.kind === 'mfa') {
      setChallenge(result.challenge)
      setPassword('')
      return
    }
    onComplete(result.context, result.recoveryCodesRemaining)
  }

  async function submit(event: FormEvent) {
    event.preventDefault(); setBusy(true); setError(null)
    try {
      finish(await signIn(organization.trim().toLowerCase(), email.trim(), password))
    } catch (reason) {
      setPassword('')
      setError(reason instanceof ApiError ? reason.message : 'Could not sign in.')
    } finally { setBusy(false) }
  }

  async function submitCode(event: FormEvent) {
    event.preventDefault()
    if (!challenge) return
    setBusy(true); setError(null)
    try {
      finish(await verifyMfa(challenge, code.trim()))
    } catch (reason) {
      setCode('')
      if (reason instanceof ApiError && reason.code === 'mfa_challenge_expired') setChallenge(null)
      setError(reason instanceof ApiError ? reason.message : 'The code could not be checked.')
    } finally { setBusy(false) }
  }

  function restart() {
    setChallenge(null); setCode(''); setUseRecovery(false); setError(null)
  }

  return (
    <div className="auth">
      <main className="auth__panel">
        <div className="auth__top">
          <Brand size="lg" />
          <button type="button" className="icon-button" onClick={() => setTheme(theme === 'dark' ? 'light' : 'dark')} aria-label="Toggle theme">{theme === 'dark' ? <Sun /> : <Moon />}</button>
        </div>
        <div className="auth__form-wrap">
          {challenge ? (
            <>
              <h1>Enter your code</h1>
              <p className="auth__lede">{useRecovery ? 'Type one of the recovery codes you saved. Each works once.' : 'Open your authenticator app and enter the 6-digit code for VeriDeploy.'}</p>
              {error && <p className="inline-alert inline-alert--danger" role="alert"><ShieldX aria-hidden="true" />{error}</p>}
              <form className="form-stack" onSubmit={(event) => void submitCode(event)} aria-label="Two-step sign-in">
                <div className="field">
                  <label htmlFor="mfa-code">{useRecovery ? 'Recovery code' : '6-digit code'}</label>
                  {useRecovery
                    ? <input key="recovery" id="mfa-code" autoComplete="off" autoCapitalize="none" spellCheck={false} value={code} onChange={(event) => setCode(event.target.value)} placeholder="abcde-fghjk" maxLength={20} required autoFocus />
                    : <input key="totp" id="mfa-code" className="code-input" inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{6}" maxLength={6} value={code} onChange={(event) => setCode(event.target.value.replace(/\D/g, ''))} required autoFocus />}
                </div>
                <button className="button button--primary button--lg button--block" disabled={busy || (useRecovery ? code.trim().length < 10 : code.length !== 6)}>
                  {busy ? <LoaderCircle className="spin" /> : null}
                  {busy ? 'Checking…' : 'Verify and sign in'}
                </button>
              </form>
              <div className="auth__alt">
                <button type="button" className="text-button" onClick={() => { setUseRecovery((value) => !value); setCode(''); setError(null) }}>{useRecovery ? <><Smartphone aria-hidden="true" /> Use my authenticator app</> : <><KeyRound aria-hidden="true" /> Use a recovery code</>}</button>
                <button type="button" className="text-button" onClick={restart}><ArrowLeft aria-hidden="true" /> Back to sign in</button>
              </div>
              <p className="auth__switch">Lost your phone and your recovery codes? Ask your organization's admin to reset your two-step sign-in.</p>
            </>
          ) : (<>
          <h1>Sign in to VeriDeploy</h1>
          <p className="auth__lede">Welcome back. Sign in to your organization to continue.</p>
          {error && <p className="inline-alert inline-alert--danger" role="alert"><ShieldX aria-hidden="true" />{error}</p>}
          {!error && notice && <p className="inline-alert inline-alert--info" role="status"><Info aria-hidden="true" />{notice}</p>}
          <form className="form-stack" onSubmit={(event) => void submit(event)} aria-label="Sign in">
            <div className="field">
              <label htmlFor="organization">Organization</label>
              <input id="organization" autoComplete="organization" autoCapitalize="none" spellCheck={false} aria-describedby="organization-hint" value={organization} onChange={(event) => setOrganization(event.target.value)} placeholder="acme" required />
              <small id="organization-hint" className="field__hint">Your organization's short name. Your admin can tell you what it is.</small>
            </div>
            <div className="field"><label htmlFor="email">Email</label><input id="email" type="email" autoComplete="username" value={email} onChange={(event) => setEmail(event.target.value)} placeholder="you@company.com" maxLength={120} required /></div>
            <div className="field">
              <label htmlFor="password">Password</label>
              <div className="input-affix">
                <input id="password" type={showPassword ? 'text' : 'password'} autoComplete="current-password" value={password} onChange={(event) => setPassword(event.target.value)} maxLength={128} required />
                <button type="button" className="input-affix__button" onClick={() => setShowPassword((value) => !value)} aria-label={showPassword ? 'Hide password' : 'Show password'} aria-pressed={showPassword}>{showPassword ? <EyeOff /> : <Eye />}</button>
              </div>
            </div>
            <button className="button button--primary button--lg button--block" disabled={busy}>
              {busy ? <LoaderCircle className="spin" /> : null}
              {busy ? 'Signing in…' : 'Sign in'}
              {!busy && <ArrowRight />}
            </button>
          </form>
          <p className="auth__switch">Need an account? Ask your organization's admin to add you.</p>
          </>)}
        </div>
        <p className="auth__footer">Your session stays in this browser and ends after one hour.</p>
      </main>

      <aside className="auth__showcase" aria-label="About VeriDeploy">
        <div className="showcase">
          <p className="showcase__eyebrow">Release safety platform</p>
          <h2>Know a release is safe before it reaches production.</h2>
          <p className="showcase__lede">VeriDeploy checks every build's security scans against your policies, explains every decision, and only lets approved releases roll out.</p>
          <div className="showcase__preview" aria-hidden="true">
            <div className="preview__header"><span className="preview__digest">checkout-api · 68fb790</span><span className="preview__badge preview__badge--success"><CheckCircle2 /> Approved</span></div>
            <ul className="preview__rules">
              <li><CheckCircle2 /> No critical vulnerabilities</li>
              <li><CheckCircle2 /> Image signature verified</li>
              <li><CheckCircle2 /> Build provenance verified</li>
              <li><CheckCircle2 /> No leaked secrets</li>
            </ul>
            <div className="preview__footer"><span>Rolled out to 100% of traffic</span><span>Example</span></div>
          </div>
          <ul className="showcase__points">
            <li><ShieldCheck aria-hidden="true" /> Clear pass, review and block decisions</li>
            <li><Fingerprint aria-hidden="true" /> Every organization's data kept separate</li>
            <li><Activity aria-hidden="true" /> Safe, gradual rollouts with automatic stop</li>
          </ul>
        </div>
      </aside>
    </div>
  )
}

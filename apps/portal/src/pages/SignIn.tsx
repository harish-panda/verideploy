import { Activity, ArrowRight, CheckCircle2, Eye, EyeOff, Fingerprint, Info, LoaderCircle, Moon, ShieldCheck, ShieldX, Sun } from 'lucide-react'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { ApiError, signIn } from '../api'
import { Brand } from '../components/Brand'
import type { TenantContext } from '../types'

export function SignIn({ onComplete, theme, setTheme, notice }: { onComplete: (context: TenantContext) => void; theme: 'dark' | 'light'; setTheme: (theme: 'dark' | 'light') => void; notice?: string | null }) {
  const [organization, setOrganization] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function submit(event: FormEvent) {
    event.preventDefault(); setBusy(true); setError(null)
    try {
      onComplete(await signIn(organization.trim().toLowerCase(), email.trim(), password))
    } catch (reason) {
      setPassword('')
      setError(reason instanceof ApiError ? reason.message : 'Could not sign in.')
    } finally { setBusy(false) }
  }

  return (
    <div className="auth">
      <main className="auth__panel">
        <div className="auth__top">
          <Brand size="lg" />
          <button type="button" className="icon-button" onClick={() => setTheme(theme === 'dark' ? 'light' : 'dark')} aria-label="Toggle theme">{theme === 'dark' ? <Sun /> : <Moon />}</button>
        </div>
        <div className="auth__form-wrap">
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

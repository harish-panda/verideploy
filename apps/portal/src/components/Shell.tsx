import { ChevronsUpDown, Compass, LoaderCircle, LogOut, Moon, Play, Rocket, Settings, ShieldCheck, ShieldX, Sun } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { initials } from '../format'
import { ROLE_LABELS } from '../roles'
import { href } from '../router'
import { SCENARIOS } from '../scenarios'
import type { ScenarioKind } from '../scenarios'
import type { TenantContext } from '../types'

function useDismiss(open: boolean, close: () => void) {
  const ref = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (!open) return
    function onPointer(event: MouseEvent) {
      if (ref.current && !ref.current.contains(event.target as Node)) close()
    }
    function onKey(event: KeyboardEvent) {
      if (event.key === 'Escape') close()
    }
    document.addEventListener('mousedown', onPointer)
    document.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('mousedown', onPointer)
      document.removeEventListener('keydown', onKey)
    }
  }, [open, close])
  return ref
}

export function ScenarioMenu({ running, onRun }: { running: ScenarioKind | null; onRun: (kind: ScenarioKind) => void }) {
  const [open, setOpen] = useState(false)
  const ref = useDismiss(open, () => setOpen(false))
  const active = SCENARIOS.find((scenario) => scenario.kind === running)
  return (
    <div className="menu-anchor" ref={ref} data-tour="run-demo">
      <button type="button" className="button button--primary" aria-haspopup="menu" aria-expanded={open} aria-label={active ? `Running ${active.label.toLowerCase()}` : 'Run demo'} disabled={running !== null} onClick={() => setOpen((value) => !value)}>
        {active ? <LoaderCircle className="spin" /> : <Play />}
        <span className="hide-sm">{active ? `Running ${active.label.toLowerCase()}…` : 'Run demo'}</span>
      </button>
      {open && (
        <div className="menu menu--end menu--wide" role="menu" aria-label="Demo releases">
          <p className="menu__label">Create a demo release with real scan results</p>
          {SCENARIOS.map((scenario) => (
            <button key={scenario.kind} type="button" role="menuitem" className={`menu__item menu__item--${scenario.kind}`} onClick={() => { setOpen(false); onRun(scenario.kind) }}>
              <span className="menu__icon" aria-hidden="true">{scenario.icon}</span>
              <span><strong>{scenario.label}</strong><small>{scenario.detail}</small></span>
            </button>
          ))}
        </div>
      )}
    </div>
  )
}

export function UserMenu({ context, theme, setTheme, onSignOut, onTour }: { context: TenantContext; theme: 'dark' | 'light'; setTheme: (theme: 'dark' | 'light') => void; onSignOut: () => void; onTour: () => void }) {
  const [open, setOpen] = useState(false)
  const ref = useDismiss(open, () => setOpen(false))
  const name = context.displayName ?? context.actor
  return (
    <div className="menu-anchor user-menu" ref={ref} data-tour="account">
      <button type="button" className="user-menu__trigger" aria-haspopup="menu" aria-expanded={open} aria-label={`Account menu for ${context.actor}`} onClick={() => setOpen((value) => !value)}>
        <span className="avatar" aria-hidden="true">{initials(name)}</span>
        <span className="user-menu__text"><strong>{name}</strong><small>{context.role ? ROLE_LABELS[context.role] : context.actor}</small></span>
        <ChevronsUpDown aria-hidden="true" />
      </button>
      {open && (
        <div className="menu menu--up" role="menu" aria-label="Account">
          <div className="menu__header"><strong>{name}</strong><small>{context.actor}</small></div>
          <a role="menuitem" className="menu__item" href={href.settings} onClick={() => setOpen(false)}><Settings aria-hidden="true" /> Settings</a>
          <button type="button" role="menuitem" className="menu__item" onClick={() => setTheme(theme === 'dark' ? 'light' : 'dark')}>
            {theme === 'dark' ? <Sun aria-hidden="true" /> : <Moon aria-hidden="true" />} {theme === 'dark' ? 'Light theme' : 'Dark theme'}
          </button>
          <button type="button" role="menuitem" className="menu__item" onClick={() => { setOpen(false); onTour() }}>
            <Compass aria-hidden="true" /> Take the tour
          </button>
          <div className="menu__separator" role="separator" />
          <button type="button" role="menuitem" className="menu__item menu__item--danger" onClick={onSignOut}><LogOut aria-hidden="true" /> Sign out</button>
        </div>
      )}
    </div>
  )
}

export type Toast = { id: number; tone: 'success' | 'danger' | 'info'; title: string; detail?: string }

export function Toasts({ toasts, dismiss }: { toasts: Toast[]; dismiss: (id: number) => void }) {
  return (
    <div className="toasts" aria-live="polite" aria-atomic="false">
      {toasts.map((toast) => (
        <div key={toast.id} className={`toast toast--${toast.tone}`}>
          <span className="toast__icon" aria-hidden="true">{toast.tone === 'success' ? <ShieldCheck /> : toast.tone === 'danger' ? <ShieldX /> : <Rocket />}</span>
          <div className="toast__text"><strong>{toast.title}</strong>{toast.detail && <small>{toast.detail}</small>}</div>
          <button type="button" className="text-button" onClick={() => dismiss(toast.id)}>Dismiss</button>
        </div>
      ))}
    </div>
  )
}

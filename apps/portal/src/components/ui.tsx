import { ArrowDown, ArrowUp, Check, ChevronDown, ChevronLeft, ChevronRight, ChevronsUpDown, Copy, LoaderCircle, X, XCircle } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { formatDateTime, relativeTime } from '../format'

export function PageHeader({ title, description, actions, meta }: { title: ReactNode; description?: ReactNode; actions?: ReactNode; meta?: ReactNode }) {
  return (
    <header className="page-header">
      <div className="page-header__text">
        <h1>{title}</h1>
        {description && <p>{description}</p>}
        {meta && <div className="page-header__meta">{meta}</div>}
      </div>
      {actions && <div className="page-header__actions">{actions}</div>}
    </header>
  )
}

export function Card({ title, description, actions, children, className = '', id, flush = false }: { title?: ReactNode; description?: ReactNode; actions?: ReactNode; children: ReactNode; className?: string; id?: string; flush?: boolean }) {
  const headingId = id ? `${id}-title` : undefined
  return (
    <section className={`card ${flush ? 'card--flush' : ''} ${className}`} id={id} aria-labelledby={title ? headingId : undefined}>
      {title && (
        <div className="card__header">
          <div>
            <h2 id={headingId}>{title}</h2>
            {description && <p>{description}</p>}
          </div>
          {actions && <div className="card__actions">{actions}</div>}
        </div>
      )}
      {flush ? children : <div className="card__body">{children}</div>}
    </section>
  )
}

export function EmptyState({ icon, title, children, action }: { icon: ReactNode; title: string; children?: ReactNode; action?: ReactNode }) {
  return (
    <div className="empty-state">
      <span className="empty-state__icon" aria-hidden="true">{icon}</span>
      <strong>{title}</strong>
      {children && <p>{children}</p>}
      {action}
    </div>
  )
}

export function SkeletonRows({ rows = 3, label }: { rows?: number; label: string }) {
  return (
    <div className="skeleton-rows" role="status" aria-label={label}>
      {Array.from({ length: rows }, (_, index) => <span key={index} />)}
    </div>
  )
}

export function CopyButton({ value, label }: { value: string; label: string }) {
  const [copied, setCopied] = useState(false)
  async function copy() {
    try {
      await navigator.clipboard.writeText(value)
      setCopied(true)
      window.setTimeout(() => setCopied(false), 1500)
    } catch {
      setCopied(false)
    }
  }
  return (
    <button type="button" className="icon-button icon-button--sm" onClick={() => void copy()} aria-label={copied ? `${label} copied` : `Copy ${label}`} title={copied ? 'Copied' : 'Copy'}>
      {copied ? <Check /> : <Copy />}
    </button>
  )
}

export function Timestamp({ value }: { value: string }) {
  return <time dateTime={value} title={formatDateTime(value)}>{relativeTime(value)}</time>
}

export function Modal({ title, description, onClose, children, footer, wide = false }: { title: string; description?: ReactNode; onClose: () => void; children: ReactNode; footer?: ReactNode; wide?: boolean }) {
  const dialogRef = useRef<HTMLDivElement>(null)
  // Held in a ref so an inline onClose does not re-run the effect and steal focus on each render.
  const closeRef = useRef(onClose)
  useEffect(() => { closeRef.current = onClose }, [onClose])

  useEffect(() => {
    const previous = document.activeElement as HTMLElement | null
    const dialog = dialogRef.current
    dialog?.querySelector<HTMLElement>('input, select, textarea, button:not([data-close])')?.focus()
    function onKey(event: KeyboardEvent) {
      if (event.key === 'Escape') closeRef.current()
      if (event.key !== 'Tab' || !dialog) return
      // Keep keyboard focus inside the dialog while it is open.
      const focusable = [...dialog.querySelectorAll<HTMLElement>('button, input, select, textarea, a[href]')].filter((element) => !element.hasAttribute('disabled'))
      const first = focusable[0]
      const last = focusable.at(-1)
      if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last?.focus() }
      else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first?.focus() }
    }
    document.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('keydown', onKey)
      previous?.focus()
    }
  }, [])

  return (
    <div className="modal-backdrop" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose() }}>
      <div className={`modal ${wide ? 'modal--wide' : ''}`} role="dialog" aria-modal="true" aria-labelledby="modal-title" ref={dialogRef}>
        <div className="modal__header">
          <div>
            <h2 id="modal-title">{title}</h2>
            {description && <p>{description}</p>}
          </div>
          <button type="button" className="icon-button" data-close onClick={onClose} aria-label="Close dialog"><X /></button>
        </div>
        <div className="modal__body">{children}</div>
        {footer && <div className="modal__footer">{footer}</div>}
      </div>
    </div>
  )
}

export type TabTone = 'neutral' | 'success' | 'warning' | 'danger'

export type TabItem<T extends string> = { value: T; label: string; count?: number; tone?: TabTone; href?: string }

/** Underline tabs used for filtering a view. Items with `href` render as links so filters are shareable. */
export function Tabs<T extends string>({ items, value, onChange, label }: { items: TabItem<T>[]; value: T; onChange?: (value: T) => void; label: string }) {
  return (
    <div className="tabs-underline" role="group" aria-label={label}>
      {items.map((item) => {
        const active = item.value === value
        const content = <>{item.label}{item.count !== undefined && <span className={`tab-count tab-count--${item.count === 0 ? 'empty' : item.tone ?? 'neutral'}`}>{item.count}</span>}</>
        return item.href ? (
          <a key={item.value} href={item.href} className={`tab-underline ${active ? 'is-active' : ''}`} aria-current={active ? 'page' : undefined}>{content}</a>
        ) : (
          <button key={item.value} type="button" className={`tab-underline ${active ? 'is-active' : ''}`} aria-pressed={active} onClick={() => onChange?.(item.value)}>{content}</button>
        )
      })}
    </div>
  )
}

export type SortDirection = 'asc' | 'desc'

export function SortHeader<K extends string>({ label, column, sort, onSort, className }: { label: string; column: K; sort: { column: K; direction: SortDirection }; onSort: (column: K) => void; className?: string }) {
  const active = sort.column === column
  const Icon = !active ? ChevronsUpDown : sort.direction === 'asc' ? ArrowUp : ArrowDown
  return (
    <th scope="col" className={className} aria-sort={active ? (sort.direction === 'asc' ? 'ascending' : 'descending') : 'none'}>
      <button type="button" className={`sort-button ${active ? 'is-active' : ''}`} onClick={() => onSort(column)}>
        {label}<Icon aria-hidden="true" />
      </button>
    </th>
  )
}

export function Select({ id, value, onChange, children, label, className = '' }: { id?: string; value: string; onChange: (value: string) => void; children: ReactNode; label?: string; className?: string }) {
  return (
    <span className={`select ${className}`}>
      <select id={id} value={value} aria-label={label} onChange={(event) => onChange(event.target.value)}>{children}</select>
      <ChevronDown aria-hidden="true" />
    </span>
  )
}

const PAGE_SIZES = [10, 25, 50]

export function Pagination({ page, pageSize, total, onPage, onPageSize, noun }: { page: number; pageSize: number; total: number; onPage: (page: number) => void; onPageSize: (size: number) => void; noun: string }) {
  const pages = Math.max(1, Math.ceil(total / pageSize))
  const first = total === 0 ? 0 : (page - 1) * pageSize + 1
  const last = Math.min(total, page * pageSize)
  return (
    <div className="pagination">
      <span className="pagination__summary" aria-live="polite">Showing <strong>{first}–{last}</strong> of <strong>{total}</strong> {noun}</span>
      <div className="pagination__controls">
        <label className="pagination__size">
          <span>Rows per page</span>
          <Select value={String(pageSize)} onChange={(value) => onPageSize(Number(value))} label="Rows per page" className="select--sm">
            {PAGE_SIZES.map((size) => <option key={size} value={size}>{size}</option>)}
          </Select>
        </label>
        <span className="pagination__page">Page {page} of {pages}</span>
        <button type="button" className="icon-button icon-button--bordered" onClick={() => onPage(page - 1)} disabled={page <= 1} aria-label="Previous page"><ChevronLeft /></button>
        <button type="button" className="icon-button icon-button--bordered" onClick={() => onPage(page + 1)} disabled={page >= pages} aria-label="Next page"><ChevronRight /></button>
      </div>
    </div>
  )
}

export function RadioCards<T extends string>({ name, legend, options, value, onChange, describedBy }: { name: string; legend: string; options: { value: T; label: string; description: string; warning?: boolean }[]; value: T; onChange: (value: T) => void; describedBy?: string }) {
  return (
    <fieldset className="radio-cards" aria-describedby={describedBy}>
      <legend>{legend}</legend>
      {options.map((option) => (
        <label key={option.value} className={`radio-card ${value === option.value ? 'is-selected' : ''} ${option.warning ? 'radio-card--warning' : ''}`}>
          <input type="radio" name={name} value={option.value} checked={value === option.value} onChange={() => onChange(option.value)} />
          <span className="radio-card__dot" aria-hidden="true" />
          <span className="radio-card__text"><strong>{option.label}</strong><small>{option.description}</small></span>
        </label>
      ))}
    </fieldset>
  )
}

/**
 * Confirmation for actions with consequences. It states what will happen, keeps the dialog open
 * while the request runs and shows the server's reason if the action fails.
 */
export function ConfirmDialog({ title, description, consequences, confirmLabel, tone = 'danger', onConfirm, onClose }: { title: string; description?: ReactNode; consequences: ReactNode[]; confirmLabel: string; tone?: 'danger' | 'primary'; onConfirm: () => Promise<void>; onClose: () => void }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  async function confirm() {
    setBusy(true)
    setError(null)
    try {
      await onConfirm()
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'The action could not complete.')
      setBusy(false)
    }
  }
  return (
    <Modal
      title={title}
      description={description}
      onClose={onClose}
      footer={<>
        <button type="button" className="button button--secondary" onClick={onClose}>Cancel</button>
        <button type="button" className={`button ${tone === 'danger' ? 'button--danger' : 'button--primary'}`} disabled={busy} onClick={() => void confirm()}>{busy ? <LoaderCircle className="spin" /> : null}{confirmLabel}</button>
      </>}
    >
      {error && <p className="inline-alert inline-alert--danger" role="alert"><XCircle aria-hidden="true" />{error}</p>}
      <ul className="consequence-list" aria-label="What will happen">
        {consequences.map((item, index) => <li key={index}>{item}</li>)}
      </ul>
    </Modal>
  )
}

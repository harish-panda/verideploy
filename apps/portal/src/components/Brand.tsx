import { useId } from 'react'

// The double-chevron mark, drawn inline so its gradients follow the theme (see --logo-* tokens).
export function BrandMark() {
  const id = useId().replace(/[^a-zA-Z0-9_-]/g, '')
  return (
    <svg className="brand__mark" viewBox="0 0 100 100" aria-hidden="true" focusable="false">
      <defs>
        <linearGradient id={`${id}t`} gradientUnits="userSpaceOnUse" x1="10" y1="50" x2="56" y2="50">
          <stop offset="0" style={{ stopColor: 'var(--logo-tri-start)' }} />
          <stop offset="1" style={{ stopColor: 'var(--logo-tri-end)' }} />
        </linearGradient>
        <linearGradient id={`${id}c`} gradientUnits="userSpaceOnUse" x1="36" y1="94" x2="92" y2="6">
          <stop offset="0" style={{ stopColor: 'var(--logo-chevron-start)' }} />
          <stop offset="1" style={{ stopColor: 'var(--logo-chevron-end)' }} />
        </linearGradient>
      </defs>
      <polygon points="10,22 10,78 56,50" fill={`url(#${id}t)`} stroke={`url(#${id}t)`} strokeWidth="2.5" strokeLinejoin="round" />
      <polygon points="36,6 92,50 36,94 36,72 64,50 36,28" fill={`url(#${id}c)`} stroke={`url(#${id}c)`} strokeWidth="2.5" strokeLinejoin="round" />
    </svg>
  )
}

export function Brand({ size = 'md' }: { size?: 'md' | 'lg' }) {
  return (
    <span className={`brand brand--${size}`} role="img" aria-label="VeriDeploy">
      <BrandMark />
      <span className="brand__word" aria-hidden="true"><span className="brand__veri">Veri</span><span className="brand__deploy">Deploy</span></span>
    </span>
  )
}

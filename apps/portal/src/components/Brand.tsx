export function Brand({ size = 'md' }: { size?: 'md' | 'lg' }) {
  // The full logo's small wordmark is illegible at UI sizes, so the mark is paired with themed text.
  return (
    <span className={`brand brand--${size}`} role="img" aria-label="VeriDeploy">
      <span className="brand__mark"><img src="/verideploy-mark.png" alt="" /></span>
      <span className="brand__word" aria-hidden="true"><span className="brand__veri">Veri</span><span className="brand__deploy">Deploy</span></span>
    </span>
  )
}

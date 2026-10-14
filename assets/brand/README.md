# VeriDeploy Brand Assets

## Current Logo (v3)

The current identity is the double-chevron mark shown in `verideploy-brand-sheet.jpg`: a navy
triangle (verification) followed by a teal chevron (forward deployment). The mark was rebuilt as
vector geometry from that sheet so it stays sharp at every size.

| File | Use |
| --- | --- |
| `verideploy-mark.svg` | Icon-only mark; switches to the dark palette when the viewer prefers dark mode |
| `verideploy-logo-v3.png` | Horizontal lockup for light backgrounds (README, report, slides) |
| `verideploy-logo-v3-dark.png` | Horizontal lockup for dark backgrounds |
| `verideploy-brand-sheet.jpg` | Reference sheet: lockups, icon sizes, social preview and palette |

The portal draws the same geometry inline in `apps/portal/src/components/Brand.tsx`, coloured
by the `--logo-*` tokens in `styles.css`, and serves `favicon.svg`, `favicon-32.png`,
`apple-touch-icon.png`, `icon-192.png`, `icon-512.png` and `social-preview.png` (1200 × 630)
from `apps/portal/public/`. The PNGs were rendered from the SVG geometry in Chrome; change the
geometry in `Brand.tsx` and `verideploy-mark.svg` together, then re-render the PNGs.

| Role | Light | Dark |
| --- | --- | --- |
| Triangle gradient | `#0B1726` → `#123F69` | `#0B2F57` → `#1F7FD1` |
| Chevron gradient | `#0F766E` → `#17B3AA` | `#0E9DB8` → `#22D3EE` |
| Wordmark "Veri" | `#0B1726` (navy) | `#FFFFFF` |
| Wordmark "Deploy" | `#0F766E` (brand teal) | `#22D3EE` (cyan) |

Keep clear space of at least half the mark's height around it, do not stretch or recolour it,
and use the single-colour versions from the sheet where gradients cannot be printed.

## Meaning

- The navy **triangle** is a release held for verification: evidence is checked first.
- The teal **chevron** that follows is forward motion: an approved release moving into delivery.
- Together they read as "fast forward", the promise of safe releases without slowing teams down.
- Navy communicates control and security; teal and cyan communicate verification and progress.

## Earlier Logos

`verideploy-logo-v1.png` (2026-09-12) combined a V, a verification check path and stacked
deployment layers. `verideploy-logo-v2.png` was a simplified review concept of the same idea.
Both are superseded by v3 and kept only as a record; the portal no longer uses them.

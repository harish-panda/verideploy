# Frontend Quality Standard

## Product Principle

The portal helps a developer answer five questions quickly: What is releasing? Is it safe? Why? What action is required? What happened afterward?

## Design System

- Define semantic tokens for background, surface, border, text, status, spacing, radius, typography and motion.
- Support light and dark themes without relying on transparency tricks.
- Use one icon family and a consistent density scale.
- Use the approved icon-only logo variant after brand finalization.

## Operational UX

- Show tenant and environment context persistently.
- Keep artifact digest, commit, workload and policy version visible on release details.
- Present mandatory failures before warnings and passed checks.
- Pair every status color with text and an icon.
- Preserve filters and provide meaningful empty states.
- Display evidence source, integrity, freshness and collection status.
- Show promotion/rollback consequences and current stable versus candidate version.

## Required States

Each data view defines loading, empty, partial, stale, unauthorized, forbidden, not-found, server-error and success behavior. Optimistic updates are allowed only when rollback is clear and security-sensitive state is not misrepresented.

## Accessibility

- Semantic HTML and landmarks
- Complete keyboard operation and visible focus
- Accessible names and error associations
- WCAG-oriented contrast and reduced-motion support
- No critical information conveyed only through color, hover or animation
- Responsive inspection and approval paths

## Engineering Quality

- Strict TypeScript and typed API boundary
- Server/client state separated intentionally
- Reusable components with documented variants
- Form validation mirrors API rules without becoming the security boundary
- Error boundaries, structured telemetry and correlation IDs
- Unit tests for logic/components and Playwright for critical flows
- Performance budgets reviewed for route payload, rendering and unnecessary dependencies

## Review Checklist

- [ ] Purpose and primary action are immediately clear
- [ ] All required states are implemented
- [ ] Keyboard and responsive behavior verified
- [ ] Status is not color-only
- [ ] Destructive/security actions communicate consequences
- [ ] API errors produce actionable UI messages
- [ ] Components use shared tokens and patterns
- [ ] Tests, screenshots and documentation are current

The completed Phase 1 assessment is recorded in `PHASE-1-PORTAL-REVIEW.md`. Later deployment and policy screens repeat this checklist when their controls are implemented.

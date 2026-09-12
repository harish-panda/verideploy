# ADR 0014: Lightweight Typed Operations Portal

- **Status:** Accepted
- **Date:** 2026-09-12

## Decision

Build the Phase 1 portal as a React 19 and strict TypeScript single-page application using Vite, semantic CSS tokens and a small reusable component layer. Use the API as the security boundary. Run locally through Vite's proxy and package the production build in an Nginx container that proxies API requests.

Use Vitest and Testing Library for component contracts and Playwright with the installed Chrome browser for desktop, mobile, keyboard and live control-plane flows. Avoid analytics, remote fonts and runtime CDN dependencies.

Use Bento Box Grid as the primary dashboard composition, with restrained Flat Design inside evidence-heavy operational panels. The asymmetric overview gives the release decision and demonstration actions more space than supporting metrics. Do not adopt the older Bento Grids label because the consulted style catalog marks it as a legacy alias for Bento Box Grid.

Derive the interface palette from the VeriDeploy navy, teal and blue logo. Maintain separate semantic values for light and dark themes instead of inverting one palette. Persist the user's theme choice locally. Keep normal form fields at least 52 pixels high and primary actions at least 44 pixels high.

Use a medium product density influenced by GitLab Pajamas: most operational text sits around 14 to 16 pixels, heading scale is restrained, spacing follows an 8-pixel rhythm where practical, and display typography is reserved for onboarding. This replaces the earlier presentation-sized dashboard treatment.

Adapt selected GitLab Pajamas patterns without copying GitLab branding or page composition. Use context-specific sidebar grouping, a tenant-aware breadcrumb, compact metadata badges and a pipeline-style summary. Map the pipeline to VeriDeploy's own release-safety lifecycle: Artifact, Evidence, Policy and Promotion. Every stage pairs color with an icon, label and textual outcome.

## Consequences

The portal remains responsive and presentation-friendly without a large UI framework or extra runtime service in development. The hierarchy is visually distinctive while dense decision, evidence and audit content remains predictable. The custom component layer requires deliberate accessibility maintenance, including automated theme contrast and control-size checks. OIDC login UX, routing for additional modules and deployment controls are added only when their backend capabilities exist.

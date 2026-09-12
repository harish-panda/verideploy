# ADR 0014: Lightweight Typed Operations Portal

- **Status:** Accepted
- **Date:** 2026-09-12

## Decision

Build the Phase 1 portal as a React 19 and strict TypeScript single-page application using Vite, semantic CSS tokens and a small reusable component layer. Use the API as the security boundary. Run locally through Vite's proxy and package the production build in an Nginx container that proxies API requests.

Use Vitest and Testing Library for component contracts and Playwright with the installed Chrome browser for desktop, mobile, keyboard and live control-plane flows. Avoid analytics, remote fonts and runtime CDN dependencies.

## Consequences

The portal remains responsive and presentation-friendly without a large UI framework or extra runtime service in development. The custom component layer requires deliberate accessibility maintenance. OIDC login UX, routing for additional modules and deployment controls are added only when their backend capabilities exist.

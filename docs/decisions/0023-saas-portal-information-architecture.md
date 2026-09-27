# ADR 0023: SaaS Portal Information Architecture

- **Status:** Accepted
- **Date:** 2026-09-26
- **Owner:** Harish

## Context

After password sign-in (ADR 0022), Harish asked for the whole portal, from sign-in onward, to
look and behave like an enterprise SaaS product. The portal was a single scrolling page of
about 5,300 pixels. Sidebar links were in-page anchors, demonstration buttons sat in the
product surface, and there were no detail pages, tables or settings area. This is an explicit
freeze override for presentation quality; no API or policy behavior changes.

## Decision

- Split the portal into routed pages: Overview, Releases, Release detail, Audit log, Runtime
  lab and Settings (see `docs/ux/DESIGN-SYSTEM.md`).
- Use hash routing implemented in `apps/portal/src/router.ts` instead of adding a router
  library, so the static nginx image needs no rewrite rules and no dependency is added.
- Move demonstration scenarios into a top-bar menu shown only to roles that can create
  releases.
- Replace the Bento dashboard styling with a neutral enterprise design system, and use an
  icon-only crop of the approved logo with a themed text wordmark.
- Fix API timestamps being read as local time: the API returns UTC without an offset, so the
  portal now parses such values as UTC.

## Consequences

- Each concern has a URL, so a release can be linked directly and the browser back button
  works.
- Role-based UI is visible: viewers see no scenario launcher and non-admins see no member
  management, matching server-side RBAC (which remains the security boundary).
- Existing Playwright specs and retained screenshots referred to the old layout. The specs are
  updated; the retained screenshots must be regenerated in the next proof run.
- Hash URLs are less clean than path URLs; moving to path routing later needs nginx rewrites.

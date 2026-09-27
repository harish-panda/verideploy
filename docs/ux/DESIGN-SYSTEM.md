# VeriDeploy Portal Design System

## Direction

The portal follows the conventions of established enterprise developer platforms (for example
GitHub, GitLab, Vercel and Linear) so a reviewer recognizes it as an operational SaaS product:

- a persistent left sidebar with the tenant, grouped navigation and an account menu
- a sticky top bar with breadcrumbs, environment, data freshness and the primary action
- one purpose per page, reached by URL, instead of one long scrolling dashboard
- neutral surfaces, 1-pixel borders and restrained color, with color reserved for status
- dense, scannable tables for collections and a main-plus-sidebar layout for detail pages

This replaces the earlier single-page Bento Box Grid composition (ADR 0023).

## Information Architecture

| Route | Page | Purpose |
| --- | --- | --- |
| `#/` | Overview | KPI cards that link to filtered releases, recent releases, recent activity |
| `#/releases` | Releases | Status tabs with counts, search, and a release table |
| `#/releases/:id` | Release detail | Identity header, safety pipeline, policy rules, evidence, workload contract, delivery |
| `#/audit` | Audit log | Searchable, outcome-filtered audit table |
| `#/services` | Services | API, agent and MCP process checks and a live agent request |
| `#/members` | Members | Organization members and the add-member dialog (admins) |
| `#/organizations` | Organizations | All organizations and the new-organization dialog (super admins) |
| `#/settings` | Settings | Organization details, your account and change password |

Hash routing keeps deep links working behind the static nginx image without server rewrites
and adds no dependency. Sign-in is a split screen with the form on the left and a product
showcase on the right (hidden below 960 pixels). There is no sign-up: members are added by
their organization's admin, and organizations by a super admin (ADR 0024).

Demo releases live in the top-bar **Run demo** menu, available to roles that can create
releases. Viewers and approvers see a **View only** cue instead. A completed demo opens its
release page and raises a toast with the decision.

## Product Language

The UI uses the plain terms common to enterprise developer platforms. API field names keep
their original identifiers.

| Internal / API term | UI term |
| --- | --- |
| Tenant | Organization |
| Tenant slug | Short name |
| `tenant_admin` | Admin |
| `platform_admin` | Super admin |
| `ci_identity` | CI service account |
| Evidence | Security scans |
| Evidence revision | Scan revision |
| Artifact digest | Image digest |
| Candidate / stable | New version / current version |
| Promotion | Deploy / rolled out |
| Runtime lab | Services |
| Scenario | Demo |

## Scrolling and Layout

- Table pages (Releases, Audit log, Members, Organizations) fit the window on desktop: the
  table scrolls inside its card with a pinned header row, while the page heading, filter tabs,
  search and pagination stay visible. Below 960 pixels the page scrolls normally.
- The Overview pairs Recent releases and Quick actions on the left with a Recent activity feed
  on the right. The feed takes its height from the left column (`contain: size`) and scrolls
  inside it, so both columns always end on the same line; below 1180 pixels it stacks with a
  capped height.
- The top bar is opaque so scrolled content never shows through it.

## Semantic Color Tokens

Colors are chosen per mode. Status always combines color, an icon and a text label.

| Role | Light | Dark | Purpose |
| --- | --- | --- | --- |
| Background | `#f6f7f9` | `#0b0e14` | Page canvas |
| Surface | `#ffffff` | `#12161f` | Cards, tables, menus |
| Border | `#e4e7ec` | `#232a38` | Card and row separation |
| Text | `#101828` | `#eef0f4` | Primary content |
| Secondary text | `#475467` | `#a3acbd` | Descriptions and metadata |
| Brand | `#0f766e` | `#2dd4bf` | Primary action and active navigation |
| Success | `#067647` | `#47cd89` | Approved, passed, healthy |
| Warning | `#b54708` | `#fdb022` | Human review, high severity |
| Danger | `#b42318` | `#f97066` | Blocked, failed, critical |
| Info | `#175cd3` | `#84adff` | Environment, in-progress |

Each status role also has a solid subtle background and border token, so badges never rely
on transparency.

## Typography and Density

- Base text 14 pixels; tables 13 pixels; page titles 22 pixels; card titles 15 pixels
- System font stack (Inter where installed), monospace for digests, commits and rule IDs
- 4 and 8 pixel spacing rhythm; cards use 16 by 20 pixel padding
- Radii: 6 pixels for chips, 8 for controls, 12 for cards and menus

## Controls

- Text fields: 40 pixels in the app and 44 pixels on sign-in, with persistent labels
- Buttons: 36 pixels standard, 30 small, 44 large
- Icon buttons: 36 by 36 pixels with an accessible name
- Focus: a 3-pixel brand-tinted ring on every interactive element
- Password fields have a show or hide toggle that reports its pressed state
- Filters use underline tabs with counts; counts are tinted by status and dimmed at zero
- Collection tables have sortable headers (`aria-sort`), 10/25/50 rows per page and a
  "Showing X–Y of N" summary; sorting and paging live in `apps/portal/src/table.ts`
- Selects use a styled native `<select>` with a chevron, so keyboard and screen-reader behavior
  stays native
- Choices that need explanation, such as a member's role, use radio cards that show what each
  option allows; granting Admin adds a warning before submission
- Audit events show plain names ("Signed in", "Scan result uploaded") with the raw action code
  in a tooltip and in search

## Brand

The full logo's wordmark is illegible at UI sizes, so the app uses an icon-only crop
(`public/verideploy-mark.png`, derived from the approved logo) on a white tile, paired with a
text wordmark that follows the theme. The full logo remains the favicon and social image.

## Required States

Every data view implements loading (skeleton rows), empty (icon, explanation, next step),
no-match for filters, error with retry or a way back, and success. The top bar shows when data
was last refreshed. A rejected session returns to sign-in with an explanation. Adding a member
happens in a modal dialog that traps focus, closes on Escape and restores focus afterwards.
Granting tenant admin shows a warning before submission.

## Theme Behavior

- Use a saved `verideploy.theme` browser preference when available
- Otherwise follow the operating system preference, falling back to light
- Set `color-scheme` per mode so native controls match

## Verification

Vitest covers sign-in, password reveal, tenant creation, invalid credentials, session expiry,
routing, active navigation, role-based actions, the members table and the add-member dialog.
Playwright verifies body, active-navigation, primary-action and blocked-status contrast in both
themes, theme persistence, keyboard focus, field sizes, and that the 390-pixel mobile layout
has no horizontal overflow.

Visual evidence under `docs/evidence/screenshots/phase1-*.png` predates this redesign and is
regenerated only during a proof run.

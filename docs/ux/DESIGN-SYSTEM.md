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
| `#/releases` | Releases | Server-paged table with service and team, status tabs with server counts, team and service filters in the URL, debounced search |
| `#/compare?a=&b=` | Compare releases | Two releases of one service: identity, changed rules first, scan facts and delivery |
| `#/inbox` | Inbox | Rollout approvals (with a required reason), rollback decisions per service and releases with warnings |
| `#/releases/:id` | Release detail | Identity header, safety pipeline, policy rules, evidence, workload contract, delivery |
| `#/compliance` | Compliance | Framework tabs, team filter, control status tiles, controls with failing services and fixes, report download |
| `#/audit` | Audit log | Server-paged audit table with outcome tabs, kind-of-event filter, debounced search and time order |
| `#/services` | Services | Service catalog: owner team, latest release and owner changes (admins) |
| `#/monitoring` | Monitoring | Service health grid, objective tiles, health and team filters, alerts view (`?view=alerts`) |
| `#/monitoring/:workloadId` | Service monitoring | Objective tiles, time-series charts with deploy markers, rollback banner, data table, alerts, settings |
| `#/teams` | Teams | Teams with member and project counts and your team role; new team (admins) |
| `#/teams/:id` | Team detail | Namespace, KPIs, the team's services and member management (admins, maintainers) |
| `#/runtime` | Runtime lab | API, agent and MCP process checks and a live agent request |
| `#/members` | Members | Organization members, add, change role, deactivate and reactivate (admins) |
| `#/organizations` | Organizations | All organizations, new organization, suspend and reactivate (super admins) |
| `#/system` | System | Super admins: migration state, queue, sealing lag, live processes and warnings |
| `#/settings` | Settings | Organization details, team ownership policy, your account and change password |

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
| MFA / TOTP | Two-step sign-in |
| Evidence | Security scans |
| Evidence revision | Scan revision |
| Artifact digest | Image digest |
| Candidate / stable | New version / current version |
| Promotion | Deploy / rolled out |
| Runtime lab | Runtime lab |
| Workload | Service |
| Project owner (`team_id`) | Owning team; no owner is shown as Shared |
| `maintainer` / `member` | Maintainer / Member (team roles) |
| Scenario | Demo |

## Scrolling and Layout

- Table pages (Releases, Services, Teams, Audit log, Members, Organizations) fit the window on desktop: the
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

The logo is the double-chevron mark (`assets/brand/README.md`). `components/Brand.tsx` draws it
inline as SVG next to a text wordmark, so both follow the theme through the `--logo-*` tokens:
navy and teal in light mode, blue and cyan in dark mode. The favicon is `public/favicon.svg`,
which switches palette with the viewer's color scheme, with PNG fallbacks for older browsers and
home-screen icons; `public/social-preview.png` is the 1200 × 630 link preview.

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

## Consequence-Aware Confirmation

Removing a team member, deactivating or reactivating a member, suspending or reactivating an
organization and changing the team ownership policy all use the shared `ConfirmDialog`. It
lists what will happen in plain language, stays open while the request runs and shows the
server's reason if the request fails. Owner changes use a dialog that states which team will
be able to release the project's services. Pages that show the shared release list or audit
trail refetch when opened, and signing out clears toasts so they never reach the next user.

## Charts (ADR 0026)

Monitoring charts are dependency-free SVG in `components/TimeSeriesChart.tsx`:
- **One series per chart**, drawn as a 2px line over a 10% wash. Gaps mark minutes without
  data, and a single point gets a ringed dot.
- **Recessive lines:** a solid hairline grid, a dashed objective line labelled on the left,
  and deploy markers labelled at the top.
- **The series color is its own token,** `--chart-series`: `#0d9488` in light mode and
  `#119e90` in dark. Both passed the dataviz palette validator against their surface; the
  brand teal failed the chroma and lightness checks. Status colors appear only in status
  badges, always with an icon and a word.
- **Reading values:** a crosshair follows the pointer. The chart is focusable, and the arrow,
  Home and End keys step through points while a live region reads each value. The latest
  value is shown as text, and every chart page offers a data-table view.
- **Refresh:** a refetch dims the previous render instead of replacing it with a skeleton.

## Server-Driven Lists (ADR 0027)

Releases and Audit log ask the server for one page at a time, with the filters written into
the request. The list stays on screen at reduced opacity while the next page loads, and
changing any filter returns to the first page. Tab counts come from the `/stats` endpoints,
so they always match the list. Searches wait 300 milliseconds after the last keystroke. The
team and service filters live in the URL, so a filtered view can be shared.

## Guided Tour

A walkthrough anyone can take at any time, from the help button in the top bar or **Take the
tour** in the account menu. The first time a person signs in from a browser, a small prompt in
the bottom-right corner offers it once; "Not now" or taking the tour stops the offer (stored per
person and organization in `localStorage`, never on the server).

- Content lives in `src/tour.ts` and depends on the role. The first step lists what the
  signed-in role can and cannot do (`ROLE_SUMMARIES`, the same wording as
  `docs/operations/DEMO-COMPANY.md`), and pages a role does not have (Members, Organizations,
  System, Run demo) are left out.
- Each step can open a page and point at an element with a matching `data-tour` attribute:
  `organization`, `nav-<page>` for every sidebar item, `run-demo`, `help` and `account`. A step
  whose target is not visible, as on a phone where the sidebar is closed, shows as a centered
  card. When you rename or remove a marked element, update the step.
- `components/Tour.tsx` is a modal dialog: the spotlight dims everything except the target, focus
  moves to each step's title, Tab stays inside the card, the arrow keys move between steps,
  Escape ends the tour and focus returns to where it started. Motion follows the global
  reduced-motion rule, and the scrim has its own light and dark token (`--tour-scrim`).
- The prompt sits above menus but below dialogs and toasts, so it never covers a confirmation.

## Registration and Delivery Controls (ADR 0031)

- **Register service** (Services page, team page) is one wide dialog: identity and owner, a type
  choice, type-specific settings, a tools editor for agents and MCP servers, and optional
  monitoring. Settings the release policy will block are listed live in a warning note
  (`serviceProfile.policyWarnings`); they never prevent registration.
- The release page's delivery card holds the delivery controls, each opening a dialog that lists
  its consequences:
  - **Deploy** for approved releases without a deployment
  - **Start rollout** once a progressive deployment is synced and healthy
  - **Pause / Resume / Abort / Roll back** in the states `src/delivery.ts` allows
  - **Approve promotion** for approvers who did not submit the release

  Abort and Roll back use the danger style and need a reason of at least 5 characters.
- Between writing desired state and GitOps reporting back, the card says "Waiting for GitOps
  sync" or "Verifying the deployment" with an info pill, never "healthy" or "degraded".

## Two-Step Sign-In (ADR 0033)

- The UI says "two-step sign-in", not MFA or TOTP, and names the apps people know (Google
  Authenticator, Microsoft Authenticator, 1Password).
- Sign-in shows a second step for enrolled members, with a switch to a recovery code and a note
  that an admin can reset a lost phone. The code field accepts digits only.
- Setup is one panel: the QR code (always black on white so any camera reads it, loaded on
  demand), the key in groups of four, and a confirm code. Recovery codes are shown once, with
  Copy and Download, and the member must press "I saved my codes" to leave.
- When the organization requires it, an unenrolled member sees only the setup page, with Sign
  out, until it is done. Settings shows each member's own card and, for admins, the
  organization switch; Members shows a Two-step column and a reset action whose confirmation
  warns that resets are how a stolen password gets used.

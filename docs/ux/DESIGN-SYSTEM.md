# VeriDeploy Portal Design System

## Direction

The portal uses **Bento Box Grid** as its primary composition and **Flat Design** inside information-dense operational panels.

Bento Box Grid fits VeriDeploy because the page contains several related but unequal signals. The release purpose and current decision need more visual weight than counts, identity metadata and audit rows. Flat treatment keeps evidence and policy explanations direct and readable without decorative noise.

The consulted UI catalog identifies **Bento Grids** as a deprecated legacy alias, so the project uses the current Bento Box Grid name and pattern.

References:

- [UI Style Guide: Bento Box Grid](https://www.uistyleguide.com/style/bento-box-grid)
- [UI UX Pro Max style catalog](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill)

## GitLab-Inspired Product Patterns

VeriDeploy adapts a small set of proven GitLab product patterns while retaining its own brand, terminology and layout:

- **Contextual navigation:** the sidebar groups release-safety destinations under one clear section.
- **Context breadcrumb:** the top bar identifies the tenant, product area and selected release.
- **Pipeline at a glance:** the selected release shows Artifact, Evidence, Policy and Promotion as a compact sequential status graph.
- **Metadata badges:** short, system-generated states remain attached to the release they describe.
- **Solid semantic status colors:** status uses predictable success, warning, danger, information and neutral roles in both modes.
- **Status redundancy:** every result combines color, icon, label and outcome text.

The pipeline is a presentation of existing release state. It does not invent jobs or claim deployment has occurred. A blocked policy therefore shows Promotion as **Stopped**, while an approved policy shows it as **Ready**.

References:

- [GitLab Pajamas navigation sidebar](https://design.gitlab.com/patterns/navigation-sidebar/)
- [GitLab Pajamas badges](https://design.gitlab.com/components/badge/)
- [GitLab Pajamas color and accessibility](https://design.gitlab.com/product-foundations/color/)
- [GitLab CI/CD pipeline mini graphs](https://docs.gitlab.com/ci/pipelines/#pipeline-mini-graphs)

## Product Density

The portal uses GitLab's product typography and spacing principles as a calibration reference, not as a copied token set. Operational text stays mostly between 14 and 16 pixels, dashboard headings are restrained, and spacing follows an 8-pixel rhythm where practical. The onboarding headline remains slightly more expressive because it introduces the product rather than operating it.

References:

- [GitLab Pajamas type fundamentals](https://design.gitlab.com/product-foundations/type-fundamentals/)
- [GitLab Pajamas spacing](https://design.gitlab.com/product-foundations/spacing/)
- [GitLab Pajamas button sizing](https://design.gitlab.com/components/button/#sizes)

## Visual Hierarchy

1. Release purpose and tenant context
2. Approved, blocked, warning and pending metrics
3. Safe and blocked demonstration actions
4. Candidate queue and immutable release identity
5. Explainable policy decision and evidence snapshot
6. Audit proof

Desktop uses a 12-column grid. The hero occupies eight columns and metrics occupy four. Decision and evidence panels use an eight/four split. The layout stacks progressively below 980 pixels and uses a mobile navigation drawer below 780 pixels.

## Semantic Color Tokens

Colors are selected independently for each mode. A status never depends on color alone; it also has text and an icon.

| Role | Dark | Light | Purpose |
| --- | --- | --- | --- |
| Canvas | `#061321` | `#edf3f7` | Page background |
| Surface | `#0d2032` | `#ffffff` | Primary cards |
| Text | `#f5f9fc` | `#10273a` | Main readable content |
| Secondary text | `#a7bacb` | `#526b7e` | Supporting copy |
| Brand | `#20d4c2` | `#066d67` | Primary actions and active state |
| Blue | `#4a9af0` | `#176bc0` | Environment and informational state |
| Success | `#33d6a0` | `#087c59` | Approved state |
| Danger | `#ff7182` | `#c6374f` | Blocked state and unsafe action |
| Warning | `#ffc15a` | `#996006` | Human review state |

The deeper light-mode teal is intentional. It preserves the logo's teal identity while supporting readable text on pale brand surfaces.

## Controls

- Standard text field: minimum 52 pixels high
- Primary and destructive button: minimum 44 pixels high
- Full-width onboarding action: minimum 52 pixels high
- Icon button: 40 by 40 pixels
- Navigation item: minimum 44 pixels high
- Visible focus outline: 3 pixels with a 3-pixel offset

Fields use persistent labels, large internal padding, clear borders and theme-specific focus colors. Placeholder text is supporting information only and never replaces a label.

## Theme Behavior

- Use a saved `verideploy.theme` browser preference when available.
- Otherwise respect the operating system preference.
- Fall back to dark mode if browser preference APIs are unavailable.
- Set `color-scheme` per mode so native controls match the selected theme.
- Keep theme persistence local and do not send it to the API or analytics.

## Verification

Playwright verifies:

- readable body, active-navigation and unsafe-action contrast in both modes
- saved light mode remains active after reload
- onboarding fields remain at least 52 pixels high
- desktop and 390-pixel mobile layouts remain usable
- keyboard focus is visible

Visual evidence:

- [Dark dashboard](../evidence/screenshots/phase1-bento-dark.png)
- [Light dashboard](../evidence/screenshots/phase1-bento-light.png)
- [Dark onboarding](../evidence/screenshots/phase1-onboarding-dark.png)
- [Light onboarding](../evidence/screenshots/phase1-onboarding-light.png)

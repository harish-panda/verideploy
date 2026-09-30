# ADR 0025: Teams, Enforced Service Ownership and Organization Lifecycle

- **Status:** Accepted
- **Date:** 2026-09-27
- **Owner:** Harish
- **Amends:** ADR 0019 (explicit freeze override), ADR 0022 and ADR 0024 (member lifecycle)

## Context

Harish asked for VeriDeploy to serve one company in which several teams each own their
own applications, agents and MCP servers, while a central platform or security group
governs all of them from one place. Before this change an organization had members with
roles but no teams. Any developer could register, release or deploy any service in the
organization. Admins could add members but could not change their role or remove their
access. A super admin could create organizations but could not stop one.

This is phase A of the post-freeze roadmap that Harish approved on 2026-09-27: teams and
service ownership, then portal and UX, audit and retention, observability, scale, and the
agent/MCP extension.

## Decision

- **Teams inside an organization.** New tenant-owned tables `teams` and `team_members`,
  covered by PostgreSQL row-level security like every other tenant table. A team member is
  either a `maintainer` or a `member`. Admins create teams. Admins and the team's own
  maintainers manage the team's membership.
- **Projects have an owning team.** `projects.team_id` is nullable. A project without a team
  is *shared* by the organization. Admins assign or clear an owner with
  `PATCH /api/v1/projects/{id}`. Existing projects are migrated as shared, so the upgrade
  changes no behavior.
- **Ownership is enforced for developers only.** A developer can create or change a
  project's workloads, releases, evidence, evaluations, deployments and rollouts only when
  they are an active member of the owning team. Organization admins govern every team.
  Approvers and viewers review across teams, and CI service accounts act for the whole
  organization. Reads stay organization-wide, so central governance sees everything. A
  refused change returns `403 team_membership_required` and writes a
  `project.change_denied` audit event.
- **Shared projects are an organization policy.** `tenant_controls.require_team_ownership`
  defaults to off. When an admin turns it on, developers are refused on shared projects
  (`403 team_ownership_required`), and any project a developer creates must belong to one of
  their teams.
- **Namespace per team.** A deployment of a team-owned service defaults to the Kubernetes
  namespace `vd-<organization>-<team>`, so quotas and RBAC can later follow ownership.
  Shared services keep `vd-<organization>`.
- **Member lifecycle.** `PATCH /api/v1/users/{id}` changes a member's role or deactivates
  them. Admins cannot change their own account or a super admin's. Deactivated members keep
  their audit history and team rows but hold no team rights.
- **Organization lifecycle.** `PATCH /api/v1/organizations/{id}` lets a super admin suspend
  or reactivate another organization. No data is deleted. The event is written to both the
  platform organization's audit trail and the affected organization's.
- **Immediate effect.** Tokens are stateless and last an hour. The identity dependency
  therefore checks on every request that the organization is not suspended and that the
  member is still active. Sign-in refuses both cases with `403` and a reason, but only after
  the password is verified, so the reason is never shown to someone guessing.
- **Directory.** `GET /api/v1/users/directory` returns only names, emails, roles and active
  state, so a maintainer who is not an admin can pick team members.
  `GET /api/v1/users` stays admin-only.
- **Portal.** New Services (catalog) and Teams pages. The runtime lab moves to `#/runtime`
  and is renamed Runtime lab. The Members page gains role change and deactivation. The
  Organizations page gains suspend and reactivate. Settings gains the team ownership policy.
  Every destructive or policy change uses a confirmation dialog that lists its
  consequences.

## Alternatives Considered

- **Teams as labels only.** Simpler, but it gives no separation between teams, which was
  the point of the request.
- **Ownership on each workload rather than each project.** Finer-grained, but it doubles
  the administration effort. A project is already the unit a repository and its team share.
- **A team claim in the signed token.** It would save a query per request, but membership
  changes would lag by up to an hour, so a database lookup was chosen instead.
- **Physical isolation per team** (separate databases or clusters). Rejected for the same
  cost and complexity reasons as ADR 0006. Namespaces per team are the proportionate step.

## Consequences

### Positive

- One organization can host many teams, and each team is limited to its own services.
- Access changes take effect on the next request rather than after token expiry.
- Every denied cross-team change leaves an audit event for the governing team.

### Negative or Risk

- Each authenticated request makes two extra indexed lookups: the organization's status and
  the member's active flag.
- CI service accounts are not team-scoped. A leaked CI token can still change any service
  in its organization. Team-scoped service accounts are future identity work.
- A maintainer can remove every other maintainer, including themselves. Admins can always
  repair the membership.
- Kubernetes namespaces per team are recorded in the desired manifest only. The local
  cluster overlay does not yet create per-team namespaces, quotas or RBAC.

## Validation

- `apps/api/tests/test_teams.py`:
  - team creation, listing, conflicts and RBAC
  - member management by maintainers and admins
  - a team member's full release, deploy and rollout flow
  - cross-team denial on every write path, with the audit event
  - approvers, admins and background jobs acting across teams
  - shared projects and the organization policy
  - owner assignment
  - catalog and team detail
  - deactivation with immediate token refusal
  - role changes and their guards, super-admin protection
  - organization suspension
  - isolation between organizations, and the directory
- `apps/api/tests/test_migrations.py`: upgrade, schema parity, downgrade and re-upgrade on
  SQLite. `apps/api/tests/test_postgres_integration.py`: the same on PostgreSQL, plus RLS
  filtering of `teams` and `team_members` for a non-owner role.
- Portal unit tests cover the Teams, team detail, Services, member deactivation, role change
  and ownership policy flows.
- A live browser walkthrough against a scratch API covered, as a super admin, an org admin
  and developers:
  - organization creation, members and teams
  - a maintainer adding members
  - developer demo releases landing in their own team
  - an admin moving a shared project to another team
  - requiring ownership and deactivating a member
  - the deactivated member's refused sign-in
  - mobile and dark layouts

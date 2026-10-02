import type { MemberRole, PortalRole, Team, TeamRole } from './types'

// Plain-language names shown in the UI; the API keeps its original role identifiers.
export const ROLE_LABELS: Record<PortalRole, string> = {
  platform_admin: 'Super admin',
  tenant_admin: 'Admin',
  developer: 'Developer',
  approver: 'Approver',
  viewer: 'Viewer',
  ci_identity: 'CI service account',
}

export const MEMBER_ROLES: { role: MemberRole; summary: string }[] = [
  { role: 'developer', summary: 'Can release and deploy the services of their own teams.' },
  { role: 'approver', summary: 'Can review releases and approve or roll back deployments.' },
  { role: 'viewer', summary: 'Can see everything but cannot change anything.' },
  { role: 'tenant_admin', summary: 'Full control of this organization, including members and settings.' },
]

export const canManageMembers = (role?: PortalRole) =>
  role === 'tenant_admin' || role === 'platform_admin'

export const canManageOrganizations = (role?: PortalRole) => role === 'platform_admin'

/** Who may register services, deploy approved releases and steer rollouts (the API's registry and deployment writers). */
export const canDeploy = (role?: PortalRole) =>
  role === 'platform_admin' || role === 'tenant_admin' || role === 'developer'

/** Who may approve a rollout to full traffic; never the release's own author. */
export const canApproveRollouts = (role?: PortalRole) =>
  role === 'platform_admin' || role === 'tenant_admin' || role === 'approver'

export const TEAM_ROLE_LABELS: Record<TeamRole, string> = {
  maintainer: 'Maintainer',
  member: 'Member',
}

export const TEAM_ROLES: { role: TeamRole; summary: string }[] = [
  { role: 'member', summary: 'Can release and deploy this team’s services.' },
  { role: 'maintainer', summary: 'Can also add and remove the team’s members.' },
]

export const canManageTeams = canManageMembers

/** Admins manage every team; maintainers manage only their own. */
export const canManageTeamMembers = (role: PortalRole | undefined, team: Pick<Team, 'my_team_role'>) =>
  canManageMembers(role) || team.my_team_role === 'maintainer'

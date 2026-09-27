import type { MemberRole, PortalRole } from './types'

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
  { role: 'developer', summary: 'Can create releases, upload scan results and deploy.' },
  { role: 'approver', summary: 'Can review releases and approve or roll back deployments.' },
  { role: 'viewer', summary: 'Can see everything but cannot change anything.' },
  { role: 'tenant_admin', summary: 'Full control of this organization, including members and settings.' },
]

export const canManageMembers = (role?: PortalRole) =>
  role === 'tenant_admin' || role === 'platform_admin'

export const canManageOrganizations = (role?: PortalRole) => role === 'platform_admin'

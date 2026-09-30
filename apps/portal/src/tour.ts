import { ROLE_LABELS } from './roles'
import { href } from './router'
import type { PortalRole, TenantContext } from './types'

/**
 * The guided walkthrough. Each step can open a page and point at an element marked with a
 * matching `data-tour` attribute; steps without a visible target show as a centered card.
 */
export type TourStep = {
  id: string
  title: string
  body: string
  route?: string
  target?: string
  can?: string[]
  cannot?: string[]
}

type RoleSummary = { can: string[]; cannot: string[] }

// What each role can and cannot do, in the same words as docs/operations/DEMO-COMPANY.md.
export const ROLE_SUMMARIES: Record<PortalRole, RoleSummary> = {
  platform_admin: {
    can: ['Create organizations and their first admin', 'Suspend or reactivate organizations', 'Watch platform health on the System page'],
    cannot: ["Work inside another organization's releases"],
  },
  tenant_admin: {
    can: ['Add members, change roles and deactivate people', 'Create teams and choose who owns each service', "Release, deploy and roll back any team's services", 'Approve rollouts that someone else created', 'Set retention rules and legal holds'],
    cannot: ['Approve a release you created yourself', 'See other organizations'],
  },
  developer: {
    can: ["Register your team's services", 'Create releases and upload scan results', 'Deploy, pause, abort and roll back', 'Set monitoring objectives and acknowledge alerts'],
    cannot: ["Change other teams' services", 'Approve a rollout to full traffic', 'Manage members or organization settings'],
  },
  approver: {
    can: ['Check releases against the policy', 'Approve rollouts to full traffic', 'Acknowledge alerts'],
    cannot: ['Create releases, upload scans or deploy', 'Approve a release you created', 'Manage members or settings'],
  },
  viewer: {
    can: ['See every release, service, alert and team', 'Verify and export the audit log', 'Download evidence bundles and the compliance report'],
    cannot: ['Change anything'],
  },
  ci_identity: {
    can: ['Create releases, upload scans and deploy'],
    cannot: ['Check releases against the policy or approve anything'],
  },
}

type StepRule = TourStep & { roles?: PortalRole[] }

const ADMINS: PortalRole[] = ['platform_admin', 'tenant_admin']
const WRITERS: PortalRole[] = ['platform_admin', 'tenant_admin', 'developer']

export function tourFor(context: TenantContext): TourStep[] {
  const role = context.role
  const summary = role ? ROLE_SUMMARIES[role] : undefined
  const steps: StepRule[] = [
    {
      id: 'welcome',
      title: 'Welcome to VeriDeploy',
      body: `VeriDeploy checks the security evidence of every release against ${context.name}'s rules, explains each decision and lets only approved releases roll out. ${role ? `You are signed in as ${article(ROLE_LABELS[role])} ${ROLE_LABELS[role]}.` : ''} This tour takes about two minutes.`,
      can: summary?.can,
      cannot: summary?.cannot,
    },
    {
      id: 'organization',
      target: 'organization',
      title: 'Your organization',
      body: `Everything you see belongs to ${context.name}. Other organizations can never see it, and you cannot see theirs.`,
    },
    {
      id: 'overview',
      route: href.overview,
      target: 'nav-overview',
      title: 'Overview',
      body: 'The state of every release at a glance: how many are approved, blocked, need review or are still waiting for scans, with the latest activity beside them.',
    },
    {
      id: 'inbox',
      route: href.inbox,
      target: 'nav-inbox',
      title: 'Inbox',
      body: 'Everything waiting on a person: rollouts to approve, rollbacks to decide and warnings to review. Items you cannot act on say who can.',
    },
    {
      id: 'releases',
      route: href.releases(),
      target: 'nav-releases',
      title: 'Releases',
      body: 'Every build with its evidence (parts list, vulnerability and secret scans, signature, build provenance) and the decision. Open one to see each rule, why it passed or failed, and how to fix it.',
    },
    {
      id: 'services',
      route: href.services,
      target: 'nav-services',
      title: 'Services',
      body: 'The catalog of every application, AI agent and MCP server, with the team that owns it and its latest release.',
    },
    {
      id: 'monitoring',
      route: href.monitoring(),
      target: 'nav-monitoring',
      title: 'Monitoring',
      body: "Each service's live health against its objectives for availability, latency and errors. A problem that starts right after a deploy points back to that release and recommends a rollback.",
    },
    {
      id: 'teams',
      route: href.teams,
      target: 'nav-teams',
      title: 'Teams',
      body: "Each team owns its services. Developers can change only their own team's services; admins and approvers govern all of them.",
    },
    {
      id: 'audit',
      route: href.audit,
      target: 'nav-audit',
      title: 'Audit log',
      body: 'Every action, who took it and when, sealed into a tamper-evident chain. Verify that nothing was altered, or export it for an auditor.',
    },
    {
      id: 'compliance',
      route: href.compliance,
      target: 'nav-compliance',
      title: 'Compliance',
      body: 'How the release rules map to NIST SSDF, SOC 2 and the EU Cyber Resilience Act, backed by evidence from real releases.',
    },
    {
      id: 'runtime',
      route: href.runtime,
      target: 'nav-runtime',
      title: 'Runtime lab',
      body: 'Ask the release-advisor AI agent about a real release. It can only read, and it shows every check it ran.',
    },
    {
      id: 'members',
      roles: ADMINS,
      route: href.members,
      target: 'nav-members',
      title: 'Members',
      body: 'Add people, set their role or deactivate them. There is no public sign-up: admins add everyone.',
    },
    {
      id: 'organizations',
      roles: ['platform_admin'],
      route: href.organizations,
      target: 'nav-organizations',
      title: 'Organizations',
      body: 'Create an organization for each company along with its first admin, and suspend one when needed.',
    },
    {
      id: 'system',
      roles: ['platform_admin'],
      route: href.system,
      target: 'nav-system',
      title: 'System',
      body: 'Platform health: the job queue, running workers, audit sealing and the database migration.',
    },
    {
      id: 'demo',
      roles: WRITERS,
      route: href.overview,
      target: 'run-demo',
      title: 'Try it yourself',
      body: 'Run demo creates a sample release with real scan results, so you can watch a decision and a rollout happen from start to finish.',
    },
    {
      id: 'finish',
      target: 'account',
      title: "You're all set",
      body: 'Change your password, switch the theme or sign out from your account menu. Take this tour again at any time from that menu or the help button at the top.',
    },
  ]
  return steps.filter((step) => !step.roles || (role !== undefined && step.roles.includes(role)))
}

function article(word: string) {
  return /^[aeiou]/i.test(word) ? 'an' : 'a'
}

// Remembered per person in this browser only, so the first-visit prompt is shown once.
const seenKey = (context: TenantContext) => `verideploy.tour.${context.id}.${context.actor}`

export function tourSeen(context: TenantContext): boolean {
  try {
    return localStorage.getItem(seenKey(context)) !== null
  } catch {
    return true
  }
}

export function markTourSeen(context: TenantContext, outcome: 'started' | 'finished' | 'dismissed') {
  try {
    localStorage.setItem(seenKey(context), outcome)
  } catch {
    // Storage can be unavailable (private mode); tourSeen then reports true, so nobody is nagged.
  }
}

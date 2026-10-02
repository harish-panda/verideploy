# ADR 0031: Service Registration and Delivery Controls in the Portal

- **Status:** Accepted
- **Date:** 2026-09-30
- **Owner:** Harish
- **Extends:** ADR 0016 (GitOps delivery), ADR 0017 (progressive delivery), ADR 0023 (portal information architecture), ADR 0025 (team ownership)

## Context

The live admin end-to-end spec (`apps/portal/e2e/admin-capabilities.spec.ts`) showed that three
actions the API already authorizes had no screen in the portal:

- registering a service
- deploying an approved release
- pausing, resuming, aborting or rolling back a rollout

Only the demo button, the seed script and direct API calls could do these. The inbox also told
people to "roll back from the release page", which had no rollback control.

## Decision

- **Register service.**
  - Services and each team page offer a form that creates the project (repository and owning
    team) and the workload with its typed profile.
  - Monitoring can optionally be set up in the same step.
  - Developers see only their own teams; admins see all.
  - If the project is created but the workload is refused, the form keeps the project and reuses
    it on the next attempt, so nothing is left half-registered.
- **Policy warnings are advisory.** As settings change, the form lists those the release policy
  will block, such as:
  - public access without sign-in
  - a write tool without human approval
  - token passthrough

  `serviceProfile.policyWarnings` mirrors `evaluate_workload_profile`; the server's decision
  stays authoritative.
- **Releases still come from CI.** The portal never creates releases or uploads scan reports.
  A person typing evidence would defeat its purpose.
- **Deploy.**
  - An approved release without a deployment offers **Deploy**, with a choice of environment,
    replicas and strategy (canary, blue-green or rolling), and a list of consequences.
  - It writes the digest-pinned desired state.
  - Sync and verification remain reported by Argo CD and the verification job, so the panel
    shows "Waiting for GitOps sync" rather than pretending the release is live.
- **Start rollout.**
  - Offered once a canary or blue-green deployment is synced and healthy.
  - The stable version is chosen from earlier approved images of the service, or "none" for a
    first release.
  - The promotion mode (automatic or wait for an approver) and the thresholds are set in the
    same dialog.
- **Rollout controls.**
  - **Pause, Resume, Abort, Roll back** appear only in the states where
    `act_on_progressive_rollout` allows them (`src/delivery.ts`). They are shown only to the
    roles that may use them.
  - Each asks for a reason of at least 5 characters, states what will happen, and is audited.
  - **Approve promotion** also appears on the release page for approvers, except on releases they
    submitted themselves (separation of duties).
- **Validation messages.** Validation errors from the API now name the field (for example
  `profile › endpoint: …`) instead of "Request failed with status 422".

## Alternatives Considered

- **A "Mark synced / verified" button.** Rejected: it would let a person assert cluster state the
  cluster never reported.
- **Letting the portal upload scan reports.** Rejected for the reason above: evidence must come
  from the tools that produced it.
- **Hiding controls and relying on the server's 403.** Rejected: people should only see actions
  they can take. The server still enforces every rule, including team ownership, which the UI
  does not fully model for developers.

## Consequences

- An admin or team developer can take a service from registration to a rolled-back release in
  the portal. Only the evidence (CI) and the cluster reports (Argo CD) come from outside.
- Two rule sets now live in the portal: the policy warnings and the rollout transitions. Both
  are unit-tested. If a server rule changes, the matching portal file must change with it.

## Validation

- `apps/portal/e2e/admin-capabilities.spec.ts`: 11 live tests pass against the disposable stack,
  including:
  - registering an application and an AI agent with warning checks
  - deploying and starting a canary
  - pausing, resuming, aborting and rolling back
- `apps/portal/src/pages/Delivery.test.tsx`:
  - profile building and policy warnings
  - the rollout transition table
  - role gating
  - a reason being required before rollback
  - separation of duties on approval
  - project reuse after a refused workload

# Release Lifecycle

## States

`DRAFT → EVIDENCE_PENDING → EVALUATING → BLOCKED | WARNING | APPROVAL_REQUIRED | APPROVED → READY_TO_DEPLOY → DEPLOYING → VERIFYING → PROMOTED | ROLLED_BACK | FAILED`

## Rules

- Creation binds tenant, workload, commit and artifact digest.
- Evidence changes after a decision create a new evaluation; they do not mutate history.
- BLOCKED is terminal for that decision version; remediation creates a new release or evaluation according to evidence type.
- WARNING is deployable only when policy explicitly permits it.
- APPROVAL_REQUIRED needs an unexpired authorized approver distinct from the submitter.
- Deployment re-verifies decision, tenant, environment, digest and expiry.
- VERIFYING promotes only when mandatory objectives pass.
- Failed verification produces ROLLED_BACK when recovery succeeds, otherwise FAILED.
- Every transition is authorized, idempotent and audited.

## Concurrency and Retry

Clients provide idempotency keys for creation and external callbacks. Workers use bounded retries with jitter, distinguish transient from policy failures, and use compare-and-set state versions. Scanner unavailable is evidence status `UNAVAILABLE`, not `PASS`.


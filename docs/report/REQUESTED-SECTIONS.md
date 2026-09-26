# VeriDeploy Report Sections

**Project title:** VeriDeploy: Evidence-Driven DevSecOps Release Safety for Cloud-Native and Agentic Workloads

These sections are written for the final project report. The suggested page lengths assume normal report formatting. Diagrams can be placed on separate pages. The abstract is kept within one page because that is the stated maximum.

## Abstract

Software teams can build and deploy an application in minutes. A successful build, however, does not show whether the software is safe to release. Security reports, artifact signatures, approvals and deployment health are often kept in different places. A reviewer may struggle to tell whether a report belongs to the exact artifact being deployed. The same problem applies to AI agents and Model Context Protocol (MCP) servers, which can also have risky tools and data access.

VeriDeploy brings this information into one release record. A developer registers an application, AI agent or MCP server and submits a release with a source commit and an immutable artifact digest. The system accepts evidence such as a software bill of materials, vulnerability report, secret scan, signature and build provenance. It checks that the evidence is valid and belongs to the release. Versioned rules then produce an approved, warning or blocked decision. The portal shows each rule result, its reason and what the developer can fix. A blocked release cannot enter the deployment path.

For approved releases, VeriDeploy supports local Kubernetes delivery and checks the running workload. A canary release can be promoted when health checks pass or aborted when they fail. Tenant access rules, role checks and audit records help keep each release traceable. The project also includes a bounded release-advisor agent and a read-only MCP server to demonstrate how agentic workloads fit the same release process.

The project was built as a local-first prototype using a FastAPI API, React portal, database-backed jobs, Docker and a kind Kubernetes cluster. Controlled tests and demonstrations showed three main results: safe evidence allowed a release, a critical vulnerability blocked a release before deployment, and poor runtime health aborted a canary. These results show that one clear, evidence-based decision can improve release safety in the tested cases. They do not prove safety for every real-world workload.

## 1. Introduction

### 1.1 Background

DevOps practices help teams deliver changes more often. A delivery pipeline can build an image, run checks and deploy it automatically. Yet those steps can be hard to review as one whole release. A vulnerability report may be stored in one tool, a signature in another and the deployment result in a third. If a report refers to a different image or an older version, a green pipeline result can be misleading.

Release safety also continues after deployment. An image can pass security checks and still fail when it runs. For example, a new version may cause more errors or respond too slowly. AI agents and MCP servers add another concern: their tool permissions, memory and access to data can change what the workload is allowed to do. Those settings should be reviewed before promotion, alongside the usual software evidence.

### 1.2 Why this project matters

VeriDeploy addresses a practical question: **What evidence supports the decision to release this exact artifact?** The answer should be easy for a developer, approver or auditor to inspect. If a required check fails, the system should show the failed rule and stop the release. If the release is deployed, the system should check whether it stays healthy. This makes the decision traceable and gives the team a clear reason to fix, approve, promote or roll back a change.

The project is also designed for a student to run and explain on one laptop. It uses one control plane and logical tenant separation, with local Docker and Kubernetes profiles. This keeps the demonstration affordable while still covering the main release flow.

Consider a normal application update. A developer has a new container image and several reports from the build pipeline. Without a shared release record, the developer must compare report names, image tags, approval messages and deployment logs by hand. A tag can move to a newer image, while the reports still describe the older one. VeriDeploy uses the image digest as a fixed identity. This gives the reviewer a simple chain: source commit, image, evidence, decision and running deployment.

The same chain works for an agent or MCP server, but its profile adds information that a normal web application may not need. An agent may be able to call tools or remember user data. An MCP server may expose tools to other software. In both cases, a change in permissions can matter as much as a change in source code. The project therefore keeps one release process and adds rules for each workload type.

### 1.3 Development process

The work followed short, testable phases. First, the release record, tenant boundary and basic policy decision were built. Next, the project added supply-chain evidence, local Kubernetes delivery and runtime checks. Later phases added canary and blue-green release controls, agent and MCP profiles, and final proof. Each phase used API or browser tests and saved evidence of the result. The final report separates implemented behavior from future extensions.

The process started with requirements and a small end-to-end release path. Each later phase added one kind of evidence or control to that path. API tests checked validation, policy rules and tenant separation. Browser tests checked whether a reviewer could understand safe and blocked releases in the portal. Local Kubernetes checks showed whether the desired image reached a running workload. A final proof script and evidence index bring these checks together for review.

This order helped keep the project focused. The team could show a complete release decision before adding more tools. It also made failures easier to find. For example, an evidence upload can be tested before the same evidence is used to authorize a deployment. The resulting prototype is meant to demonstrate a sound release-safety method, rather than to replace a company's full CI/CD platform.

## 2. Analysis and Requirements

### 2.1 Problem analysis

The release process has several gaps when its evidence is spread across tools:

1. **Evidence may be incomplete or unrelated.** A report can be missing, stale or linked to a different artifact.
2. **A pass/fail summary hides details.** A single status does not explain which control failed or how to fix it.
3. **Approval can become stale.** New evidence must be evaluated again before an older decision can authorize deployment.
4. **Deployment success is not runtime health.** A rollout needs readiness and health checks after it starts.
5. **Workloads have different risks.** Applications, agents and MCP servers share a release flow, but agents and MCP servers need extra checks for tools, scopes, endpoints and consent.
6. **Tenant data must stay separate.** A user from one tenant must not see or change another tenant's release.

The analysis leads to one main rule: a release decision must be tied to the tenant, workload, artifact digest, current evidence and policy version. The result must keep the individual rule outcomes. Only a current approved decision can authorize deployment.

### 2.2 People and systems involved

The **developer** registers a workload, submits a release and reads the result. A **tenant administrator** manages the tenant's projects and limits. An **approver** can authorize a controlled promotion, but cannot approve a release they created. An **auditor** reads the evidence and history without changing them. CI or a local build process produces reports and submits them to the API. The delivery controller applies an approved change and returns deployment observations. These roles have different rights because seeing a report, submitting a release and approving promotion are different responsibilities.

The release also crosses several system boundaries. The portal sends requests to the API. The API checks identity and tenant context before reading or writing the database. External tools produce evidence; VeriDeploy checks its format and subject before using it. A deployment request crosses from the control plane to GitOps and Kubernetes. A result from Kubernetes or a runtime analysis comes back as another recorded observation. Each boundary needs an explicit identity, artifact digest or state check so that information is not trusted merely because it arrived.

### 2.3 Example release cases

Three cases show the expected behavior. In the **safe case**, the reports belong to the submitted digest and the required rules pass. The release becomes eligible for controlled delivery. In the **blocked case**, a critical vulnerability or missing required proof appears. The decision records the failed rule and a fix; no deployment is started. In the **runtime failure case**, pre-deployment checks pass, but the canary has poor health after it starts. The rollout is aborted and the candidate no longer receives traffic. These cases test different parts of the system. A pre-deployment gate alone cannot catch the third case.

The project also checks isolation and retry behavior. A user from another tenant should not gain access by guessing a release ID. If a client repeats the same release request after a timeout, the system should return the same logical release. If the client reuses that request key with different content, the system should reject it clearly.

### 2.4 UML analysis model

The class diagram shows the main records and their relationships. It is a simplified analysis model; it does not list every database field.

```mermaid
classDiagram
    class Tenant {
      id
      name
    }
    class Project {
      id
      name
    }
    class Workload {
      id
      type
      profileVersion
    }
    class Release {
      id
      commitSha
      artifactDigest
      evidenceRevision
      state
    }
    class Evidence {
      type
      subjectDigest
      reportHash
      producer
    }
    class Decision {
      outcome
      policyVersion
      evidenceRevision
      decidedAt
    }
    class RuleResult {
      ruleName
      result
      reason
      remediation
    }
    class Deployment {
      desiredDigest
      strategy
      state
    }
    class AuditEvent {
      actor
      action
      occurredAt
    }
    Tenant "1" --> "many" Project
    Project "1" --> "many" Workload
    Workload "1" --> "many" Release
    Release "1" --> "many" Evidence
    Release "1" --> "many" Decision
    Decision "1" --> "many" RuleResult
    Release "1" --> "many" Deployment
    Tenant "1" --> "many" AuditEvent
```

The sequence diagram shows the decision path and what happens after an approved release is deployed. Scanner reports are produced by CI or local tools and then uploaded to VeriDeploy. The API validates them before policy evaluation.

```mermaid
sequenceDiagram
    actor Developer
    participant Portal
    participant API as VeriDeploy API
    participant Store as Release store
    participant Policy as Policy engine
    participant Delivery as GitOps and Kubernetes
    Developer->>Portal: Submit release and artifact digest
    Portal->>API: Create tenant-scoped release
    API->>Store: Save release and audit event
    Developer->>Portal: Upload scanner reports
    Portal->>API: Submit evidence
    API->>Store: Validate and store evidence revision
    Portal->>API: Request evaluation
    API->>Policy: Evaluate current evidence
    Policy-->>API: Rule results and decision
    API->>Store: Save decision and audit event
    API-->>Portal: Show outcome and reasons
    alt Current approved decision
      API->>Delivery: Request digest-pinned delivery
      Delivery-->>API: Deployment and health result
      API->>Store: Save verification and rollout events
    else Blocked or stale decision
      API-->>Portal: Show failure and remediation
    end
```

The model makes the release the centre of the record. One release can have several evidence items and more than one decision over time. A new evidence revision may lead to a new decision, while the earlier decision remains part of the history. The rule results explain a decision in smaller pieces. The deployment is linked to the release so a reviewer can compare the intended digest with the observed result. Tenant ownership starts at the top of the model and must be enforced through every related record.

### 2.5 System-level requirements

These describe what the whole system must achieve:

- **SR-01 Release control:** Keep one traceable case for each release, from submission to final outcome.
- **SR-02 Evidence-based decision:** Use current evidence for the exact artifact and explain every required check.
- **SR-03 Safe promotion:** Stop blocked releases before deployment and stop unhealthy candidates during rollout.
- **SR-04 Tenant separation:** Keep each tenant's projects, releases, evidence and actions separate.
- **SR-05 Workload coverage:** Support applications, AI agents and MCP servers in the same release process, with extra rules where needed.
- **SR-06 Auditability:** Keep who did what, when it happened, and why a decision or rollout changed.
- **SR-07 Local operation:** Run the main demonstration on local, low-cost infrastructure.

Together, these requirements describe the outcome expected from the full project. The main success measure is not the number of tools connected. It is whether a reviewer can trace a release from its submitted artifact to its evidence, decision and delivery result, and whether the system stops the defined unsafe cases.

### 2.6 Software-level functional requirements

- **FR-01 Identity and access:** Validate signed identity claims, roles and tenant context before protected actions.
- **FR-02 Registry:** Store tenant-scoped projects and versioned application, agent and MCP workload profiles.
- **FR-03 Release creation:** Bind a release to a commit SHA and immutable image digest; handle repeated requests safely.
- **FR-04 Evidence intake:** Validate and retain the original and normalized scanner reports, their source, hash and artifact binding. Redact secret values.
- **FR-05 Policy decision:** Apply versioned rules in a stable order. Save approved, warning or blocked outcomes with the reason and remediation for each rule.
- **FR-06 Decision freshness:** Invalidate an earlier decision when the evidence revision changes.
- **FR-07 Approval:** Restrict manual promotion to authorized approvers and prevent a release creator from approving their own promotion.
- **FR-08 Delivery:** Produce digest-pinned desired state only for a current approved release. Track deployment and GitOps results.
- **FR-09 Runtime checks:** Record readiness, observed digest and health results. Promote, pause, abort or roll back a progressive rollout under its rules.
- **FR-10 Portal and audit:** Show the release timeline, evidence, rule results, workload profile and recorded actions to permitted users.

These functions work as a chain. The registry defines the workload. Release creation fixes the artifact identity. Evidence intake checks the reports. Policy produces a decision. Approval and delivery use that current decision. Runtime checks record what happened after deployment. The portal and audit history make the entire chain understandable.

### 2.7 Software-level quality requirements

- **Security:** Missing tenant context or required evidence must cause a denial, not a pass. Cross-tenant access must fail without revealing another tenant's record.
- **Integrity:** Evidence must be tied to the artifact digest. Decisions must keep their policy and evidence revision so an old approval cannot be reused after a change.
- **Reliability:** A failed background job or deployment check must remain visible and safe to retry. Duplicate submissions must not create duplicate logical releases.
- **Usability:** The portal must show status in words as well as color, support keyboard use and make failure reasons easy to scan.
- **Privacy:** Tokens and secret findings must not be written into normal logs or displayed as raw matched values.
- **Maintainability:** API contracts, migrations, tests and module boundaries must remain clear enough for another developer to change a rule without changing the entire system.
- **Performance and resources:** A cached decision retrieval targets under one second, and local evaluation targets under 30 seconds excluding scanning and deployment. These are design targets, not a claim of measured production performance.

### 2.8 Acceptance conditions and scope

The requirements can be checked with a few direct demonstrations. A safe application release should produce an approved decision and reach controlled deployment. A release with a critical vulnerability, a leaked secret or evidence for another digest should be blocked with an understandable reason. An unsafe agent tool or MCP permission should fail its workload rule. A user from one tenant should be unable to read or change another tenant's records. A canary with bad runtime results should abort. Repeating a valid request should not create a second logical release.

The local prototype has clear limits. It validates reports made by CI or local tools, but does not operate a hosted scanner service. It exposes metrics and accepts runtime evidence, but does not include a full Prometheus and Grafana installation. It uses logical tenancy, not a separate cluster for every tenant. These limits keep the semester project practical and keep the claims tied to what was demonstrated.

## 3. Problem Description and Module Description

The core problem is that a team may deploy a release without a complete and trustworthy explanation of its safety. VeriDeploy turns the release into a record that joins the artifact, evidence, policy result and deployment outcome. Its modules are parts of one control plane and portal, not separate microservices.

### 3.1 Identity, tenant and registry

This module checks who is making a request and which tenant they belong to. Role checks limit actions such as uploading evidence or promoting a release. Project and workload records describe what is being released. A workload profile states whether it is an application, AI agent or MCP server. Agent and MCP profiles also declare tools, endpoints, permissions and data access so policy can check them.

The work begins when the API receives a request. It reads the signed identity claims and checks the requested role and tenant. Service queries then use the same tenant boundary when finding a project, workload or release. This matters because a guessed record ID must not grant access. In the PostgreSQL profile, row-level security adds another tenant boundary at the database. Tenant quotas also limit how many projects, workloads and releases can be created. The output of this module is a trusted actor and workload context for the rest of the release flow.

### 3.2 Release and evidence management

Release management creates one case for a commit and image digest. An idempotency key helps retries return the same logical release. The evidence module accepts reports from CI or local tools, checks their shape and artifact digest, and keeps both the original report and the fields needed by policy. It supports SBOM, vulnerability, secret, signature and provenance reports. Secret matches are redacted. VeriDeploy receives these reports; it does not run a bundled scanner service.

Each report has a different purpose. The SBOM lists software components. A vulnerability report identifies known findings and their severity. A secret scan warns about exposed credentials. Signature and provenance reports help establish who built the artifact and which artifact was checked. The normalizers turn these different report formats into fields that policy can read, while retaining the original report for later inspection. A canonical hash helps detect a changed report. When evidence changes, the release evidence revision changes too. This ensures the decision engine does not reuse an approval made for an older evidence set.

### 3.3 Policy, decision and approval

The policy module reads the current release evidence and applies versioned rules. It gives a separate result for each rule, followed by an approved, warning or blocked outcome. A required failure blocks the release even if other checks pass. When evidence changes, the old decision is no longer current. The approval module adds a human check for sensitive promotion and records the approver's action and reason.

For example, a valid SBOM does not cancel out a critical vulnerability. The reviewer sees both results. Rules for an agent can also check its declared tool authority, data classification and memory use. MCP rules can check remote transport, authorization settings, consent and task binding. The rules are deterministic Python code, which makes the result repeatable for a given policy version and evidence set. The saved decision includes each observed value and a suggested remedy. Manual promotion uses role checks and separation of duties so a release creator cannot approve their own release.

### 3.4 Deployment and runtime safety

The delivery module prepares a digest-pinned Kubernetes change after a current approved decision. The local demonstration uses kind, Kustomize and Argo CD. Runtime verification checks what was actually deployed and whether it is ready. Progressive delivery supports rolling, canary and blue-green strategies. It uses error rate, response time, availability and sample count to decide whether a candidate can continue. An unhealthy canary can be aborted and traffic returned to the stable version.

The digest pin matters because a mutable image tag could later point to different content. Delivery creates desired state for the approved digest and records the requested deployment. GitOps reconciliation and Kubernetes observations then show whether that state was reached. Runtime checks compare the observed image digest and readiness with the requested release. In a canary, only part of the traffic reaches the candidate while its metrics are checked. A good result allows promotion; a bad or insufficient result prevents an unsafe promotion. The rollout record preserves the reason for promotion, pause, abort or rollback.

### 3.5 Portal, audit and proof

The React portal gives developers and reviewers a readable view of the release, its evidence, failed rules, remediation and rollout state. Audit events keep the actor, tenant, action and time for important changes. Test suites, local deployment scripts and an evidence index make the project reproducible. The system exposes Prometheus-compatible metrics, but a full monitoring service stack is outside the implemented prototype.

The portal presents the release as a timeline, from submission and evidence upload to decision and deployment. It uses text labels as well as color so a blocked result is still clear without relying on color alone. Reviewers can inspect the workload profile and the rule that caused a block. The audit history answers who performed a material action and when. Proof scripts and saved screenshots support the report's claims. They also make it easier to repeat a failed case during a demonstration instead of relying on a one-time result.

### 3.6 Agent and MCP demonstration

A bounded release-advisor agent and a read-only MCP server run as separate demo processes. The agent can discover and call the MCP server's release-safety tools, then show a safe or blocked recommendation and trace. It cannot change a release or run arbitrary customer tools. This module demonstrates the protocol path while the policy engine remains the authority for release decisions.

This extension has a narrow purpose: to show a real agent-to-MCP call alongside the normal application release path. The agent's default response is deterministic, so the demo does not require a hosted language model. The MCP tools return structured release-safety information and do not mutate production state. The portal can show the process health and execution trace. This makes the agentic part observable without giving the agent deployment authority.

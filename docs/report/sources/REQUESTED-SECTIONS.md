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

DevOps practices help teams deliver changes more often. A delivery pipeline can build an image, run checks and deploy it automatically. Yet those steps can be hard to review as one whole release. A vulnerability report may be stored in one tool, a signature in another and the deployment result in a third. If a report refers to a different image or an older version, a green pipeline result can be misleading. Published guidance on securing delivery pipelines makes the same point [1].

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

The release process has several gaps when its evidence is spread across tools. The first is that the evidence itself may be incomplete or unrelated. A report can be missing, it can be stale, or it can describe a different artifact from the one being deployed, and nothing in a typical pipeline checks that connection. The second gap is that a pass or fail summary hides the detail that matters. A single status does not say which control failed or what the developer should do about it, so a reviewer learns that something is wrong without learning what to fix.

Approval can also become stale. Evidence changes when a build is rescanned or an image is rebuilt, and a decision reached against an older set of reports should not continue to authorize a deployment, so the release has to be evaluated again before it can proceed. A successful deployment is not the same as a healthy one either. A rollout can finish and still leave a version that produces more errors or responds too slowly, which means readiness and health must be checked after the rollout starts rather than assumed from the fact that it completed.

Two further gaps come from what is being released and who is releasing it. Workloads do not all carry the same risks: applications, AI agents and MCP servers can share one release flow, but agents and MCP servers need extra checks on their tools, scopes, endpoints and consent, because a change in permissions can matter as much as a change in source code. Tenant data must also stay separate, so that a user from one organization can neither see nor change another organization's release.

The analysis leads to one main rule. A release decision must be tied to the tenant, the workload, the artifact digest, the current evidence and the policy version. The result must keep the individual rule outcomes rather than reduce them to a single score, and only a current approved decision can authorize a deployment.

### 2.2 Analysis model

The analysis model turns those gaps into the records the system has to keep and the rules that connect them. Its centre is the release: one record standing for a single attempt to ship one artifact. Everything else either describes that release or results from it, which is what lets a reviewer answer the safety question in one place instead of across several tools.

An organization owns teams, and a team owns the services it ships. A service, called a workload, is an application, an AI agent or an MCP server, and it carries a profile describing what that workload is allowed to do. A release belongs to one workload and names two fixed things: the source commit it was built from and the artifact digest of the image that was produced. The digest is what makes the model work, because it is the one identifier that cannot quietly change. A tag can be moved to a newer image; a digest cannot.

Evidence attaches to the release rather than to the service. Each piece of evidence, whether a bill of materials, a vulnerability report, a secret scan, a signature verification or a build provenance statement, records which artifact it describes and is accepted only when that matches the release digest. The pieces present at one moment together form an evidence revision. A decision is produced from one evidence revision by one version of the policy, and it keeps every rule's result, the value that was observed and the suggested remedy rather than a single score. Because the decision names the revision it came from, new evidence makes an earlier decision out of date automatically, which is the model's answer to the stale-approval gap.

The release also has a state, and the states are deliberately few. A release waits for evidence, is evaluated, and ends as approved, warning or blocked. A finished release can leave its final state only by returning to waiting for evidence, which is exactly what a new evidence revision causes. Only a release whose current decision is approved can produce a deployment, and a deployment in turn produces runtime observations: whether the expected digest is really running, whether it became ready, and how it behaves once traffic reaches it. A progressive rollout adds its own steps and measurements above that. Every change of consequence also produces an audit event, so the question of who did what, and why, has the same single place to be answered.

Two constraints cut across the whole model. Every record belongs to exactly one organization, and that ownership is checked on each read and write rather than inferred from a record's identifier, so guessing an identifier gains nothing. Nothing about a release is overwritten either: new evidence, new decisions and new observations are added alongside the old ones, so how a release reached its outcome stays readable afterwards. Section 2.5 shows these records and their relationships as a class diagram, and Chapter 4 turns the model into the database schema and the modules that enforce it.

### 2.3 People and systems involved

The **developer** registers a workload, submits a release and reads the result. A **tenant administrator** manages the tenant's projects and limits. An **approver** can authorize a controlled promotion, but cannot approve a release they created. An **auditor** reads the evidence and history without changing them. CI or a local build process produces reports and submits them to the API. The delivery controller applies an approved change and returns deployment observations. These roles have different rights because seeing a report, submitting a release and approving promotion are different responsibilities.

The release also crosses several system boundaries. The portal sends requests to the API. The API checks identity and tenant context before reading or writing the database. External tools produce evidence; VeriDeploy checks its format and subject before using it. A deployment request crosses from the control plane to GitOps and Kubernetes. A result from Kubernetes or a runtime analysis comes back as another recorded observation. Each boundary needs an explicit identity, artifact digest or state check so that information is not trusted merely because it arrived.

### 2.4 Example release cases

Three cases show the expected behavior. In the **safe case**, the reports belong to the submitted digest and the required rules pass. The release becomes eligible for controlled delivery. In the **blocked case**, a critical vulnerability or missing required proof appears. The decision records the failed rule and a fix; no deployment is started. In the **runtime failure case**, pre-deployment checks pass, but the canary has poor health after it starts. The rollout is aborted and the candidate no longer receives traffic. These cases test different parts of the system. A pre-deployment gate alone cannot catch the third case.

The project also checks isolation and retry behavior. A user from another tenant should not gain access by guessing a release ID. If a client repeats the same release request after a timeout, the system should return the same logical release. If the client reuses that request key with different content, the system should reject it clearly.

### 2.5 UML class diagram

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

### 2.6 System-level requirements

These describe what the whole system must achieve:

- **SR-01 Release control:** Keep one traceable case for each release, from submission to final outcome.
- **SR-02 Evidence-based decision:** Use current evidence for the exact artifact and explain every required check.
- **SR-03 Safe promotion:** Stop blocked releases before deployment and stop unhealthy candidates during rollout.
- **SR-04 Tenant separation:** Keep each tenant's projects, releases, evidence and actions separate.
- **SR-05 Workload coverage:** Support applications, AI agents and MCP servers in the same release process, with extra rules where needed.
- **SR-06 Auditability:** Keep who did what, when it happened, and why a decision or rollout changed.
- **SR-07 Local operation:** Run the main demonstration on local, low-cost infrastructure.

Together, these requirements describe the outcome expected from the full project. The main success measure is not the number of tools connected. It is whether a reviewer can trace a release from its submitted artifact to its evidence, decision and delivery result, and whether the system stops the defined unsafe cases.

### 2.7 Software-level functional requirements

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

### 2.8 Software-level quality requirements

- **Security:** Missing tenant context or required evidence must cause a denial, not a pass. Cross-tenant access must fail without revealing another tenant's record.
- **Integrity:** Evidence must be tied to the artifact digest. Decisions must keep their policy and evidence revision so an old approval cannot be reused after a change.
- **Reliability:** A failed background job or deployment check must remain visible and safe to retry. Duplicate submissions must not create duplicate logical releases.
- **Usability:** The portal must show status in words as well as color, support keyboard use and make failure reasons easy to scan.
- **Privacy:** Tokens and secret findings must not be written into normal logs or displayed as raw matched values.
- **Maintainability:** API contracts, migrations, tests and module boundaries must remain clear enough for another developer to change a rule without changing the entire system.
- **Performance and resources:** A cached decision retrieval targets under one second, and local evaluation targets under 30 seconds excluding scanning and deployment. These are design targets, not a claim of measured production performance.

### 2.9 Acceptance conditions and scope

The requirements can be checked with a few direct demonstrations. A safe application release should produce an approved decision and reach controlled deployment. A release with a critical vulnerability, a leaked secret or evidence for another digest should be blocked with an understandable reason. An unsafe agent tool or MCP permission should fail its workload rule. A user from one tenant should be unable to read or change another tenant's records. A canary with bad runtime results should abort. Repeating a valid request should not create a second logical release.

The local prototype has clear limits. It validates reports made by CI or local tools, but does not operate a hosted scanner service. It exposes metrics and accepts runtime evidence, but does not include a full Prometheus and Grafana installation. It uses logical tenancy, not a separate cluster for every tenant. These limits keep the semester project practical and keep the claims tied to what was demonstrated.

## 3. Module Description

VeriDeploy turns the release into a record that joins the artifact, evidence, policy result and deployment outcome. Its modules are parts of one control plane and portal, not separate microservices. The sections below describe each module and what it is responsible for.

### 3.1 Identity, tenant and registry

This module checks who is making a request and which tenant they belong to. Role checks limit actions such as uploading evidence or promoting a release. Within an organization, teams own the services they ship, so a developer can change only their own team's services, while admins, approvers and auditors read across the whole organization and refusals are recorded. A super admin can suspend an organization and an admin can deactivate a member, each taking effect on the next request. Project and workload records describe what is being released. A workload profile states whether it is an application, AI agent or MCP server. Agent and MCP profiles also declare tools, endpoints, permissions and data access so policy can check them.

The work begins when the API receives a request. It reads the signed identity claims and checks the requested role and tenant. Service queries then use the same tenant boundary when finding a project, workload or release. This matters because a guessed record ID must not grant access. In the PostgreSQL profile, row-level security [2] adds another tenant boundary at the database. Tenant quotas also limit how many projects, workloads and releases can be created. The output of this module is a trusted actor and workload context for the rest of the release flow.

### 3.2 Release and evidence management

Release management creates one case for a commit and image digest. An idempotency key helps retries return the same logical release. The evidence module accepts reports from CI or local tools, checks their shape and artifact digest, and keeps both the original report and the fields needed by policy. It supports SBOM, vulnerability, secret, signature and provenance reports; the SBOM fields it keeps follow the published minimum elements for a bill of materials [3]. Secret matches are redacted. VeriDeploy receives these reports; it does not run a bundled scanner service.

Each report has a different purpose. The SBOM lists software components. A vulnerability report identifies known findings and their severity. A secret scan warns about exposed credentials. Signature and provenance reports help establish who built the artifact and which artifact was checked. The normalizers turn these different report formats into fields that policy can read, while retaining the original report for later inspection. A canonical hash helps detect a changed report. When evidence changes, the release evidence revision changes too. This ensures the decision engine does not reuse an approval made for an older evidence set.

### 3.3 Policy, decision and approval

The policy module reads the current release evidence and applies versioned rules. It gives a separate result for each rule, followed by an approved, warning or blocked outcome. A required failure blocks the release even if other checks pass. When evidence changes, the old decision is no longer current. The approval module adds a human check for sensitive promotion and records the approver's action and reason.

For example, a valid SBOM does not cancel out a critical vulnerability. The reviewer sees both results. Rules for an agent can also check its declared tool authority, data classification and memory use. MCP rules can check remote transport, authorization settings, consent and task binding. The rules are deterministic Python code, which makes the result repeatable for a given policy version and evidence set. The saved decision includes each observed value and a suggested remedy. Manual promotion uses role checks and separation of duties so a release creator cannot approve their own release.

### 3.4 Deployment and runtime safety

The delivery module prepares a digest-pinned Kubernetes change after a current approved decision. The local demonstration uses kind, Kustomize and Argo CD [4]. Runtime verification checks what was actually deployed and whether it is ready. Progressive delivery supports rolling, canary and blue-green strategies. It uses error rate, response time, availability and sample count to decide whether a candidate can continue. An unhealthy canary can be aborted and traffic returned to the stable version.

The digest pin matters because a mutable image tag could later point to different content. Delivery creates desired state for the approved digest and records the requested deployment. GitOps reconciliation and Kubernetes observations then show whether that state was reached. Runtime checks compare the observed image digest and readiness with the requested release. In a canary, only part of the traffic reaches the candidate while its metrics are checked. A good result allows promotion; a bad or insufficient result prevents an unsafe promotion. The rollout record preserves the reason for promotion, pause, abort or rollback.

### 3.5 Portal, audit and proof

The React portal gives developers and reviewers a readable view of the release, its evidence, failed rules, remediation and rollout state. Audit events keep the actor, tenant, action and time for important changes, and Section 3.7 describes how those events are made tamper-evident. Test suites, local deployment scripts and an evidence index make the project reproducible. The system exposes Prometheus-compatible metrics, which the monitoring module in Section 3.7 collects and compares against each service's objectives.

The portal presents the release as a timeline, from submission and evidence upload to decision and deployment. It uses text labels as well as color so a blocked result is still clear without relying on color alone. Reviewers can inspect the workload profile and the rule that caused a block. The audit history answers who performed a material action and when. Proof scripts and saved screenshots support the report's claims. They also make it easier to repeat a failed case during a demonstration instead of relying on a one-time result.

### 3.6 Agent and MCP demonstration

A bounded release-advisor agent and a read-only MCP server run as separate demo processes. The agent can discover and call the MCP server's release-safety tools, then show a safe or blocked recommendation and trace. It cannot change a release or run arbitrary customer tools. This module demonstrates the protocol path while the policy engine remains the authority for release decisions.

This extension has a narrow purpose: to show a real agent-to-MCP call alongside the normal application release path. The agent's default response is deterministic, so the demo does not require a hosted language model. The MCP tools return structured release-safety information and do not mutate production state. The portal can show the process health and execution trace. This makes the agentic part observable without giving the agent deployment authority.

### 3.7 Monitoring, governance and platform operations

Three further modules support the release flow rather than form a step in it.

Service monitoring continues after a deployment has finished. A built-in collector probes health endpoints and scrapes Prometheus-format metrics from an allowlist of targets, stores per-minute rollups with latency histograms, and compares each service against availability, response-time and error-rate objectives with a seven-day error budget. Alerts open, update and resolve on their own, and when a deployment happened shortly before a regression the alert names the release that should be rolled back. This is what separates a one-time runtime check, described in Section 3.4, from continuous release-aware monitoring.

Governance keeps the record trustworthy over time. Audit events are sealed into a hash chain for each organization, so an edited, missing, reordered or truncated event can be detected and named, and an exported trail in JSON or CSV can be verified offline. Retention removes raw scanner reports once they pass the retention window while keeping their hashes and the fields the policy rules read, so an old decision stays explainable, and a legal hold exempts a release from pruning. Compliance reporting combines rule results with checks on how the organization runs VeriDeploy and maps them to NIST SSDF, SOC 2, ISO 27001, PCI DSS, HIPAA, the EU Cyber Resilience Act and an AI governance view, as indicative status rather than certification.

Platform operations keep the system correct when more than one process is running. Evaluation jobs are claimed in a single conditional update, so two workers cannot take the same job; stuck jobs are recovered with bounded retries; and a separate worker process drains the queue and shuts down gracefully. Database migrations take an advisory lock so concurrent instances cannot apply them twice, processes record heartbeats, and a super-admin system view reports queue depth and sealing progress. These modules are what allow the same code to run as one local process or as several replicas with a shared PostgreSQL database.

## 4. System Design

### 4.1 Introduction

System design turns the requirements into a structure that can be built. VeriDeploy's design had to tie every release to its artifact, evidence, decision and deployment and stop unsafe releases before and after deployment, while being built with a small team, running on a single resource-constrained machine and still behaving like a real multi-tenant platform. This chapter covers the architecture, the main design decisions, the detailed design, the database design and the supporting tools.

### 4.2 Architectural Design

#### 4.2.1 Architectural Style

A **modular monolith** was chosen instead of independent microservices. The control plane is one FastAPI application with one database, divided into modules with clear responsibilities: identity and tenancy, teams, the service registry, release orchestration, evidence, policy, delivery, monitoring, governance and background jobs. Each module owns its tables and rules, and other modules use its functions rather than its data. For example, every change to a release, its evidence, a deployment or a rollout calls one function, `service.authorize_team_use`, to check team ownership. This keeps the code understandable and allows a module to become a separate service later.

#### 4.2.2 High-Level Architecture

At runtime there are three groups of processes. The **control plane** answers requests from the portal, the CI pipeline and the agent, and is the only component that writes to the database. The optional **worker** evaluates queued releases, seals the audit log and collects monitoring data; without it, the control plane does this work itself. The **demonstration workloads**, an AI agent and an MCP server, share the control plane's image but run separately with read-only access.

VeriDeploy works alongside external systems it does not replace: CI runs the scanners and uploads reports, Argo CD applies the approved state from Git, Argo Rollouts [5] shifts traffic during progressive releases, and deployed services expose health and metrics endpoints (Figure 4.1).

```mermaid
flowchart LR
    portal["Web portal"]
    ci["CI pipeline"]
    agent["AI agent"]
    mcp["MCP server"]
    api["Control plane<br/>(FastAPI)"]
    worker["Worker"]
    db[("Database")]
    git["Git"]
    argo["Argo CD +<br/>Argo Rollouts"]
    k8s["Kubernetes<br/>(kind)"]

    portal --> api
    ci --> api
    agent --> mcp --> api
    api --> db
    worker --> db
    api --> git --> argo --> k8s
    api -.->|monitoring| k8s
```

*Figure 4.1: High-level architecture of VeriDeploy*

#### 4.2.3 Internal Structure of the Control Plane

Requests pass through the routes and their dependencies, which establish who the caller is and what they may do, and then reach a domain module. The release service sits at the centre, calling the evidence normalizers, the policy engine and the job queue as needed.

#### 4.2.4 Layered Design

The code is arranged in layers (Table 4.1), and each layer calls only the one beneath it. Because the domain layer does not depend on web requests, the same function can be called by a route, the worker or a test.

| Layer | Responsibility |
| --- | --- |
| Presentation (portal) | Pages, shared components, routing and the single API client |
| API | Routing, input validation, identity, role and tenant checks |
| Domain | Release lifecycle, policy, teams, monitoring, governance, two-step sign-in |
| Integration | Scanner report normalizers, monitoring collector, MCP client and server |
| Persistence | Data models, database sessions and schema migrations |
| Platform | Job claiming, the maintenance cycle and metrics |

*Table 4.1: Layers of the VeriDeploy control plane*

#### 4.2.5 Request Processing

Every protected request follows the same steps. The input is validated, the bearer token's signature, issuer, audience and expiry are checked, and the system confirms that the organization is active and the member has not been deactivated, so removal takes effect at once. Password-only sessions are refused for members using two-step verification, and a role guard checks the action. The database session then records the caller's organization for tenant isolation, and the domain function makes the change and writes an audit event in the same transaction.

#### 4.2.6 Cross-Cutting Concerns

Some concerns affect every module, so they were designed once and applied consistently. **Security** follows a deny-by-default principle: every route declares the roles allowed to call it, and tenant scoping is applied both in queries and in the database. **Auditing** records every significant change, including refused attempts, with the actor, action, target and outcome. **Errors** use stable codes such as `release_not_approved` together with a readable message, and internal exception text is never returned to the client. **Observability** comes from a small metrics middleware shared by all three VeriDeploy processes. **Configuration** is supplied through environment variables, and outside the development environment the system refuses to start with the default signing secret.

### 4.3 Design Rationale and Trade-off Studies

Each significant decision was recorded as an Architecture Decision Record (ADR) stating the problem, the decision, the alternatives and the consequences; thirty-three were written. The most important are summarised below.

#### 4.3.1 Modular Monolith versus Microservices

Microservices allow independent deployment and scaling, but every service needs its own deployment and contract, and every call between services can fail (Table 4.2).

| Factor | Modular monolith | Microservices |
| --- | --- | --- |
| Memory use | One process, one database | Many processes and databases |
| Consistency of related changes | One database transaction | Requires a saga or outbox |
| Failure cases to handle | Function calls | Network failures between services |
| Independent scaling | Whole API scales together | Each service scales alone |
| Fault isolation | Larger failure domain | Smaller failure domains |

*Table 4.2: Qualitative comparison of architectural styles*

The deciding requirement was consistency: when evidence arrives, it must be stored, the evidence revision increased and the old decision invalidated together. This is one transaction in a single database, but would need complex coordination across services. The monolith's weaknesses were later reduced with a separate worker and multiple API copies on PostgreSQL.

#### 4.3.2 Database-Backed Job Queue versus Redis

Redis was the original choice for the job queue, but jobs are stored in the main database instead, so that a decision and its job are saved together and no extra service is needed. A load test with twenty simulated users, mixing reads with complete release flows, checked that this was sufficient (Table 4.3).

| Run | Workers | Throughput | p95 latency | Errors | Queue drained after |
| --- | --- | --- | --- | --- | --- |
| Steady load | 1 | 508 req/s | 64 ms | 0 % | 110 s |
| Worker killed and restarted | 1 | 439 req/s | 79 ms | 0 % | 95 s |
| After fix | 1 | 360 req/s | 114 ms | 0 % | 2.9 s |
| After fix | 2 | 335 req/s | 124 ms | 0 % | 3.0 s |

*Table 4.3: Load test results for the database job queue*

Across 4,927 jobs, including two competing workers and a killed worker, no job ran twice or was lost. The slow drain in the first two runs came from a worker defect that was then fixed, so Redis was not needed.

#### 4.3.3 Python Rules versus a Policy Language

The Open Policy Agent (OPA) was originally proposed for release rules. However, each rule needs the evidence, workload profile and artifact digest together, and must return an identifier, severity, observed value and remediation deterministically. Plain Python functions met these needs with one language and one test runner, so OPA and Kyverno remain future extensions, and the cluster does not yet have a separate admission-time policy check.

#### 4.3.4 Approach to Multi-Tenancy

Three approaches to separating organizations were compared (Table 4.4).

| Approach | Isolation | Cost | Chosen |
| --- | --- | --- | --- |
| Separate database per tenant | Strongest | Very high | No |
| Separate schema per tenant | Strong | High | No |
| Shared schema with tenant ID and row-level security | Good, two layers | Low | Yes |

*Table 4.4: Multi-tenancy approaches*

A database per tenant is strongest but multiplies databases, migrations and backups. The shared schema was chosen with two layers: application queries are always filtered by organization, returning "not found" for another organization's records, and PostgreSQL row-level security blocks any faulty query from crossing organizations. This suits organizations that trust the platform operator.

#### 4.3.5 Choice of Database

PostgreSQL provides row-level security and supports several API copies, while SQLite is a single file that is easy to back up for demonstrations. Both use the same migrations, and a migration-parity test confirms they produce the same schema.

#### 4.3.6 GitOps versus Direct Deployment

Calling the Kubernetes API directly would require cluster credentials outside the cluster. With GitOps, the control plane produces a digest-pinned desired state and Argo CD pulls it from Git with a read-only key, keeping a history of what was meant to run. Because this is eventually consistent, the portal shows "requested", "synced" and "verified" as separate stages.

#### 4.3.7 Local Kubernetes versus a Cloud Cluster

A cloud cluster needs a paid account and carries credential risk, whereas kind runs a full cluster inside Docker at no cost. A memory budget was set for each runtime profile (Table 4.5), and the application namespace was capped at 1.5 CPU cores, 2 GiB of memory and twelve pods so a rollout cannot starve the control plane.

| Profile | Contents | Memory target |
| --- | --- | --- |
| Core | Portal, API, worker, database | 3 to 4 GB |
| Delivery | Core plus kind, Argo CD and workloads | 8 to 11 GB |
| Full demonstration | All components together | 13 to 16 GB peak |

*Table 4.5: Memory budget for each runtime profile*

#### 4.3.8 Built-in Monitoring versus a Full Monitoring Stack

Running Prometheus and Grafana permanently would cost about 350 MB. Instead, each process exposes Prometheus-format metrics and a built-in collector stores one summary per service per minute, with Prometheus and Grafana optional. This also lets an alert raised within thirty minutes of a deployment be linked to that release with a rollback recommendation.

#### 4.3.9 Identity and Sign-in

Instead of an external identity provider, VeriDeploy issues its own tokens in the OpenID Connect claim format, so a provider can replace it later, and hashes passwords with scrypt. TOTP was chosen for two-step verification because it works with any authenticator app; WebAuthn needs an HTTPS origin and SMS codes are weaker.

#### 4.3.10 Audit Log Sealing

The audit log is a hash chain in which each event includes the previous event's hash. Sealing runs in the background and before every verification or export, rather than on every write, so audited operations do not wait for each other. After the load test, 19,143 sealed events verified with no backlog.

### 4.4 Detailed System Design

This section models the system with data flow and UML diagrams.

#### 4.4.1 Context Diagram (Level 0 DFD)

The context diagram treats the system as one process. Figure 4.2 shows its human users and Figure 4.3 its external systems. No external party can change a decision directly; only new evidence, evaluated again, can.

```mermaid
flowchart LR
    dev["Developer"]
    appr["Approver"]
    aud["Auditor"]
    admin["Administrator"]
    vd(("VeriDeploy"))
    dev -->|"rollout actions"| vd
    vd -->|"decision, remediation"| dev
    appr -->|"approval + reason"| vd
    aud -->|"queries"| vd
    vd -->|"audit export"| aud
    admin -->|"members, teams"| vd
```

*Figure 4.2: Context diagram, human actors*

```mermaid
flowchart LR
    ci["CI pipeline"]
    git["Git and<br/>Argo CD"]
    svc["Running<br/>services"]
    vd(("VeriDeploy"))
    ci -->|"release, scanner reports"| vd
    vd -->|"decision"| ci
    vd -->|"desired state"| git
    git -->|"sync and health"| vd
    svc -->|"health, metrics"| vd
```

*Figure 4.3: Context diagram, external systems*

#### 4.4.2 Level 1 Data Flow Diagram

The level 1 diagram divides the system into its main processes and data stores. It is shown in two parts: Figure 4.4 covers the path from sign-in to a decision, and Figure 4.5 covers what happens afterwards.

```mermaid
flowchart LR
    ci["CI"]
    p1(("1.0<br/>Authenticate"))
    p3(("3.0<br/>Create<br/>release"))
    p4(("4.0<br/>Ingest<br/>evidence"))
    p5(("5.0<br/>Evaluate"))
    d1[("D1 Users")]
    d3[("D3 Releases")]
    d4[("D4 Evidence")]
    d5[("D5 Decisions")]
    ci --> p1
    p1 <--> d1
    p1 --> p3 --> d3
    ci -->|"reports"| p4 --> d4
    d3 --> p5
    d4 --> p5 --> d5
```

*Figure 4.4: Level 1 DFD, part 1: from release to decision*

```mermaid
flowchart LR
    d5[("D5 Decisions")]
    p6(("6.0<br/>Deliver"))
    p7(("7.0<br/>Monitor"))
    p8(("8.0<br/>Audit"))
    d6[("D6 Deployments")]
    d7[("D7 Metrics")]
    d8[("D8 Audit log")]
    argo["Argo CD"]
    d5 --> p6 <--> d6
    p6 --> argo
    d6 --> p7 <--> d7
    d8 --> p8
```

*Figure 4.5: Level 1 DFD, part 2: delivery, monitoring and audit*

In the first part, authentication (1.0) verifies the caller, release creation (3.0) records a release for an exact artifact digest, and evidence ingestion (4.0) checks and stores scanner reports. Evaluation (5.0) reads the stored evidence, never the raw request, so a decision always matches what is saved. Service registration (2.0) is omitted to keep the figure small; it writes the workload profiles that process 5.0 reads.

In the second part, delivery (6.0) accepts only an approved decision made for the current evidence, sends a manifest to Argo CD and records the result. Monitoring (7.0) stores metrics and alerts for each deployed service. Every process writes to the audit store (D8), which the audit process (8.0) uses for verification, exports and compliance reports.

#### 4.4.3 Level 2 Data Flow Diagram

The level 2 diagram opens up one level 1 process. Evaluation (5.0) is shown because it is where the release decision is actually made.

```mermaid
flowchart LR
    d3[("D3 Releases")]
    d4[("D4 Evidence")]
    d5[("D5 Decisions")]
    d9[("D9 Rule packs")]
    p51(("5.1<br/>Load current<br/>evidence"))
    p52(("5.2<br/>Select rule<br/>pack"))
    p53(("5.3<br/>Check required<br/>evidence"))
    p54(("5.4<br/>Check evidence<br/>content"))
    p55(("5.5<br/>Check workload<br/>profile"))
    p56(("5.6<br/>Compose<br/>outcome"))
    d3 --> p51
    d4 --> p51
    p51 --> p52
    d9 --> p52
    p52 --> p53 --> p54 --> p55 --> p56 --> d5
    p53 -->|"missing evidence"| p56
```

*Figure 4.6: Level 2 DFD, inside evaluation (5.0)*

Loading (5.1) reads the release and its current evidence revision, so the decision is made from stored evidence rather than from the request. Rule-pack selection (5.2) fixes the policy version, which is what makes a decision reproducible later. The three checking stages then run in a fixed order: required evidence must be present and bound to the artifact digest (5.3), the content of that evidence is judged against thresholds such as vulnerability severity (5.4), and the workload profile adds rules for agents and MCP servers (5.5). Missing required evidence short-circuits to the outcome, which is what makes the engine fail closed. Composition (5.6) collects every rule result with its observed value and remedy, derives approved, warning or blocked from them, and writes the decision together with the evidence revision and policy version it used.

#### 4.4.4 Use Case Diagrams

VeriDeploy has six roles: platform administrator, organization administrator, developer, approver, viewer and CI identity. In the diagrams, actors are drawn as rectangles and use cases as rounded shapes. Figure 4.7 shows the administration and governance use cases, and Figure 4.8 shows the release and delivery use cases.

```mermaid
flowchart LR
    sa["Platform<br/>admin"]
    oa["Org<br/>admin"]
    vw["Viewer /<br/>Auditor"]
    u1(["Create organization"])
    u2(["Manage members and teams"])
    u3(["Set organization controls"])
    u4(["Verify and export audit log"])
    u5(["View compliance report"])
    sa --- u1
    oa --- u2 & u3
    vw --- u4 & u5
```

*Figure 4.7: Use cases for administration and governance*

```mermaid
flowchart LR
    ci["CI<br/>identity"]
    dv["Developer"]
    ap["Approver"]
    u1(["Create release"])
    u2(["Upload evidence"])
    u3(["View decision"])
    u4(["Deploy and roll out"])
    u5(["Pause, abort, roll back"])
    u6(["Approve promotion"])
    ci --- u1 & u2
    dv --- u3 & u4 & u5
    ap --- u3 & u6
```

*Figure 4.8: Use cases for release and delivery*

**Use case: Create release.** The CI identity sends the commit identifier, the artifact digest and an idempotency key for a service it is allowed to change. The system checks that the digest is an immutable SHA-256 digest rather than a tag, checks the organization's quota, creates the release in the "evidence pending" state and records an audit event. A repeated request with the same key returns the original release, the same key with different content is rejected, and a caller whose team does not own the service is refused and the refusal is audited.

**Use case: Approve promotion.** When a canary has passed its health analysis but requires approval, an approver reviews the rule results and measurements and promotes it with a written reason, which is recorded. If the approver also created the release, the request is refused, enforcing separation of duties.

#### 4.4.5 Roles and Permissions

Roles control the first stage of access (Table 4.6). A second, data-dependent stage requires developers to belong to the owning team and prevents approvers from approving their own releases.

| Role | Permitted actions |
| --- | --- |
| Platform admin | Everything, including creating organizations and viewing system status |
| Organization admin | Manage members, teams and controls; all release and delivery actions |
| Developer | Register services, create releases, upload evidence, deploy, control rollouts |
| Approver | Evaluate releases and approve promotions |
| Viewer | Read-only access |
| CI identity | Create releases, upload evidence and request deployments |

*Table 4.6: Roles and their permissions*

#### 4.4.6 Component Diagrams

In Figure 4.9, the identity component turns tokens into identities and enforces roles, the release service coordinates the lifecycle, policy, normalizer and job components, and a shared security component provides tokens, hashing, encryption and the audit hash. The portal similarly reaches the server only through one API client.

```mermaid
flowchart TB
    routes["Routes"]
    ident["Identity<br/>and RBAC"]
    svc["Release<br/>service"]
    life["Lifecycle"]
    pol["Policy"]
    norm["Normalizers"]
    jobs["Jobs"]
    sec["Security"]
    routes --> ident --> sec
    routes --> svc
    svc --> life & pol & norm & jobs
```

*Figure 4.9: Component diagram of the control plane*

#### 4.4.7 Class Diagrams

Figure 4.10 shows organizations, users, teams and their services, and Figure 4.11 shows a release with its evidence and decisions. A release can have several decisions over time, each explained by its rule results.

```mermaid
classDiagram
    class Tenant {
      +slug
      +name
      +status
    }
    class User {
      +email
      +role
      +is_active
      +mfa_enabled()
    }
    class Team {
      +slug
      +name
    }
    class Project {
      +slug
      +team_id
    }
    class Workload {
      +workload_type
      +profile
    }
    Tenant "1" -- "*" User
    Tenant "1" -- "*" Team
    Team "0..1" -- "*" Project : owns
    Project "1" -- "*" Workload
```

*Figure 4.10: Class diagram, organization and registry*

```mermaid
classDiagram
    class Release {
      +commit_sha
      +artifact_digest
      +state
      +evidence_revision
    }
    class Evidence {
      +kind
      +status
      +content_hash
      +subject_digest
    }
    class Decision {
      +policy_version
      +evidence_revision
      +outcome
    }
    class RuleResult {
      +rule_id
      +outcome
      +remediation
    }
    Release "1" -- "*" Evidence
    Release "1" -- "*" Decision
    Decision "1" -- "*" RuleResult
```

*Figure 4.11: Class diagram, release, evidence and decision*

#### 4.4.8 Policy Rule Design

The policy engine is the heart of the release decision. Rules run in a fixed order and each returns pass, warn or fail. If any rule fails, the release is blocked; if none fails but at least one warns, it receives a warning; only when every rule passes is it approved. The individual results are always kept, so a reviewer can see exactly which rule caused a block.

The first group of rules checks that each of the five types of evidence (software bill of materials, vulnerability scan, secret scan, signature and provenance) is present and bound to the artifact digest. The second group checks what the evidence says, and the third depends on the workload type. Table 4.7 lists the second and third groups.

| Rule | Applies to | Fails when |
| --- | --- | --- |
| sbom.non_empty | All | The SBOM lists no components |
| vulnerabilities.no_critical | All | Any critical vulnerability is found |
| vulnerabilities.high_review | All | Any high vulnerability (warning only) |
| secrets.none_detected | All | Any secret is found |
| artifact.signature_verified | All | The signature is not verified |
| artifact.provenance_verified | All | Provenance is not verified |
| application.public_authentication | Application | Public access without authentication |
| application.least_privilege_identity | Application | Default or root service account |
| agentic.tools_declared | Agent, MCP | No tools are declared |
| agentic.high_impact_approval | Agent, MCP | A write tool runs without human approval |
| agentic.telemetry_enabled | Agent, MCP | Telemetry is turned off |
| agent.memory_bounded | Agent | Persistent memory is unsafe |
| mcp.remote_authorization | MCP | Remote access lacks OAuth checks |
| mcp.no_token_passthrough | MCP | User tokens are forwarded |
| mcp.user_consent | MCP | Tools run without user consent |
| mcp.task_context_binding | MCP | Tasks are not bound to the caller |
| mcp.protocol_current | MCP | Older protocol version (warning only) |

*Table 4.7: Content and workload rules in the policy engine*

Including the ten evidence rules, an application is checked against 18 rules, an AI agent against 20 and an MCP server against 24. Every failure carries a remediation message, for example "Patch or replace affected dependencies and rebuild the artifact."

#### 4.4.9 Sequence Diagrams

**Release evaluation.** When the CI pipeline requests an evaluation, the API stores a job and returns at once. Workers claim a job with a single conditional database update, so only one of them can succeed. As Figure 4.12 shows, the winning worker reuses an existing decision for the same evidence revision, or runs the rules and stores a new one. A job left running for more than five minutes is returned to the queue, and it is marked as timed out after three attempts.

```mermaid
sequenceDiagram
    participant W1 as Worker A
    participant DB as Database
    participant P as Policy engine
    W1->>DB: load release and evidence
    alt decision exists for revision
        W1->>DB: reuse decision
    else new revision
        W1->>P: evaluate rules
        P-->>W1: outcome and results
        W1->>DB: save decision
    end
    W1->>DB: mark job succeeded
```

*Figure 4.12: Sequence diagram, evaluating a release*

**Agent and MCP server.** In Figure 4.13, the agent screens the user's question for injected instructions, keeps only the server's read-only tools and then calls one of them. Inside the MCP server, the user's token is never forwarded; it is exchanged for a viewer-role token following the OAuth 2.0 Token Exchange standard (RFC 8693) [6].

```mermaid
sequenceDiagram
    actor U as User
    participant AG as Agent
    participant M as MCP server
    U->>AG: question + release id
    AG->>AG: screen for injection
    AG->>M: list tools
    M-->>AG: tools
    AG->>AG: keep read-only tools
    AG->>M: get_release_decision
    M-->>AG: structured result
    AG-->>U: recommendation + trace
```

*Figure 4.13: Sequence diagram, agent calling the MCP server*

**Canary analysis.** In Figure 4.14, the candidate version receives a share of traffic, and its error rate, response time, availability and sample count are compared with thresholds to decide whether to promote it, hold it for approval or abort it.

```mermaid
sequenceDiagram
    actor Dev as Developer
    participant API
    participant R as Argo Rollouts
    Dev->>API: start canary
    API->>API: check approved decision
    API->>R: rollout with candidate
    R-->>API: health measurements
    alt all thresholds pass
        API->>API: promote or await approval
    else any threshold fails
        API->>API: abort
        R->>R: return traffic to stable
    end
```

*Figure 4.14: Sequence diagram, canary analysis*

The default thresholds are an error rate of at most one percent, a 95th percentile response time of at most 500 milliseconds, availability of at least 99 percent and at least 100 samples. Too few samples counts as a failure, because a canary that receives little traffic may look healthy only because it has not really been tested.

#### 4.4.10 State Diagrams

The release lifecycle (Figure 4.15) is enforced by a transition table. There is no path from "blocked" to "approved": only new evidence leads to a fresh evaluation, so a block cannot be overridden. Rollouts have a similar state machine with pause, resume, promote, abort and rollback.

```mermaid
stateDiagram-v2
    [*] --> evidence_pending
    evidence_pending --> evaluating
    evaluating --> approved
    evaluating --> warning
    evaluating --> blocked
    approved --> evidence_pending: new evidence
    warning --> evidence_pending: new evidence
    blocked --> evidence_pending: new evidence
```

*Figure 4.15: State diagram of a release*

#### 4.4.11 Activity Diagrams

Figure 4.16 shows how an uploaded report is validated. A valid report is normalized, stripped of secrets, hashed and stored, and the evidence revision increases, making the previous decision out of date.

```mermaid
flowchart TD
    a(["Report uploaded"]) --> b{"Caller owns<br/>service?"}
    b -- No --> x1["Refuse and audit"]
    b -- Yes --> c{"Valid and<br/>under 8 MB?"}
    c -- No --> x2["Reject with reason"]
    c -- Yes --> d{"Digest matches<br/>release?"}
    d -- No --> x3["Reject mismatch"]
    d -- Yes --> e(["Continue to storage"])
```

*Figure 4.16: Activity diagram, validating a scanner report*

#### 4.4.12 Deployment Diagram

Figure 4.17 shows the local Kubernetes profile, in which the cluster runs inside Docker on one host. Other profiles are local development with SQLite, Docker Compose with PostgreSQL, and a high-availability profile with two API copies and a worker. Containers have resource limits and health probes; the API is limited to 250 millicores and 256 MiB.

```mermaid
flowchart LR
    portal["Portal<br/>(browser)"]
    subgraph kind["kind cluster in Docker"]
        api["API pod"]
        pvc[("1 GiB volume")]
        agent["Agent pod"]
        mcp["MCP pod"]
        argo["Argo CD"]
    end
    gh["GitHub"]
    portal -->|"port 30080"| api
    api --- pvc
    agent --> mcp --> api
    argo -->|"read-only"| gh
```

*Figure 4.17: Deployment diagram, local Kubernetes profile*

### 4.5 Database Design

#### 4.5.1 Overview

The schema has 24 tables created by 14 migrations. Every organization-owned table carries a `tenant_id`, keys are UUIDs and times are stored in UTC. The tables cover identity, the service registry, releases and evidence, decisions, delivery, monitoring and governance.

#### 4.5.2 Entity-Relationship Diagrams

Figure 4.18 covers organizations, services, releases and decisions, and Figure 4.19 covers delivery, monitoring and governance. The `tenants` table is the root of the model, and a project's team is optional because unowned projects are shared.

```mermaid
erDiagram
    TENANTS ||--o{ USERS : "has"
    TENANTS ||--o{ TEAMS : "has"
    TEAMS |o--o{ PROJECTS : "owns"
    PROJECTS ||--o{ WORKLOADS : "contains"
    WORKLOADS ||--o{ RELEASES : "produces"
    RELEASES ||--o{ EVIDENCE : "collects"
    RELEASES ||--o{ DECISIONS : "receives"
    DECISIONS ||--o{ RULE_RESULTS : "explains"
```

*Figure 4.18: ER diagram, organization, registry and decisions*

```mermaid
erDiagram
    RELEASES ||--o{ DEPLOYMENTS : "deploys"
    DEPLOYMENTS ||--o| PROGRESSIVE_ROLLOUTS : "rolls out"
    PROGRESSIVE_ROLLOUTS ||--o{ ROLLOUT_ANALYSES : "measures"
    WORKLOADS ||--o{ METRIC_POINTS : "records"
    WORKLOADS ||--o{ MONITOR_ALERTS : "raises"
    TENANTS ||--o{ AUDIT_EVENTS : "logs"
    TENANTS ||--|| AUDIT_CHAIN_HEADS : "seals"
```

*Figure 4.19: ER diagram, delivery, monitoring and governance*

#### 4.5.3 Data Dictionary

The most important tables are described below. Columns common to every table, such as the primary key and the organization identifier, are not repeated.

| Column | Type | Description |
| --- | --- | --- |
| email | Text (120) | Unique within the organization |
| password_hash | Text (200) | scrypt hash with its parameters |
| role | Text (30) | One of the six roles |
| is_active | Boolean | False after deactivation |
| mfa_secret | Text (255) | Encrypted two-step secret |
| mfa_last_step | Integer | Prevents code reuse |
| mfa_locked_until | Timestamp | End of lockout period |

*Table 4.8: users*

| Column | Type | Description |
| --- | --- | --- |
| project_id | UUID | Owning project |
| name | Text (120) | Unique within the project |
| workload_type | Text (30) | Application, AI agent or MCP server |
| profile | JSON | Validated, type-specific settings |

*Table 4.9: workloads*

| Column | Type | Description |
| --- | --- | --- |
| workload_id | UUID | Service being released |
| commit_sha | Text (64) | Source commit |
| artifact_digest | Text (100) | Immutable image digest |
| state | Text (30) | Lifecycle state |
| evidence_revision | Integer | Increases with each new report |
| created_by | Text (120) | Used for separation of duties |
| legal_hold | Boolean | Protects evidence from pruning |

*Table 4.10: releases*

| Column | Type | Description |
| --- | --- | --- |
| release_id | UUID | Release the report belongs to |
| kind | Text (40) | SBOM, vulnerability, secret, signature or provenance |
| status | Text (20) | Pass, fail or unavailable |
| content_hash | Text (64) | SHA-256 of the report |
| subject_digest | Text (100) | Must equal the release digest |
| payload | JSON | Normalized facts and original report |
| pruned_at | Timestamp | Set when the original was removed |

*Table 4.11: evidence*

| Column | Type | Description |
| --- | --- | --- |
| decision_id | UUID | Parent decision |
| rule_id | Text (80) | Name of the rule |
| outcome | Text (20) | Pass, warn or fail |
| message | Text (500) | Observed value |
| remediation | Text (500) | How to fix a failure |

*Table 4.12: rule_results*

| Column | Type | Description |
| --- | --- | --- |
| release_id | UUID | Release being deployed |
| strategy | Text (30) | Rolling, canary or blue-green |
| desired_digest | Text (100) | Digest that was requested |
| observed_digest | Text (100) | Digest actually running |
| state | Text (30) | Pending to healthy, degraded or failed |

*Table 4.13: deployments*

| Column | Type | Description |
| --- | --- | --- |
| actor_id | Text (120) | Who performed the action |
| action | Text (80) | What was done |
| target_type, target_id | Text | What it was done to |
| outcome | Text (20) | Success or refusal |
| sequence | Integer | Position in the hash chain |
| event_hash | Text (64) | Hash including the previous event |

*Table 4.14: audit_events*

#### 4.5.4 Normalization

The core tables are in third normal form: rule results, team memberships and rollout measurements each have their own tables rather than lists inside a parent row. Two exceptions are deliberate. Workload profiles and evidence reports are stored as JSON because their shape varies, with profiles validated against a strict schema, and `tenant_id` is copied onto child tables so each can carry its own row-level security policy.

#### 4.5.5 Keys, Constraints and Indexes

Unique constraints enforce business rules in the database (Table 4.15). Indexes follow real queries: organization and creation time for paged lists, status and creation time for the worker's queue, and organization, service and minute for metric charts.

| Unique on | Rule enforced |
| --- | --- |
| Release: organization, workload, digest | An artifact is released only once per service |
| Evidence: organization, release, kind | One current report of each type |
| Idempotency: organization, operation, key | A key is used for one request only |
| Audit: organization, sequence | No gaps or duplicates in the chain |

*Table 4.15: Unique constraints and the rules they enforce*

#### 4.5.6 Tenant Isolation in the Database

On PostgreSQL, every organization-owned table has a row-level security policy:

```sql
ALTER TABLE evidence ENABLE ROW LEVEL SECURITY;
CREATE POLICY evidence_tenant_isolation ON evidence
  USING (tenant_id = current_setting('verideploy.tenant_id', true))
  WITH CHECK (tenant_id = current_setting('verideploy.tenant_id', true));
```

The application sets `verideploy.tenant_id` for each transaction, so it cannot leak to the next request, and connects as a non-owner role because owners bypass these policies. A test confirms every organization-owned table is covered.

#### 4.5.7 Migration Strategy

Schema changes are made only through Alembic migrations, each with an upgrade and a downgrade, applied at start-up. On PostgreSQL, an advisory lock ensures that several application copies starting together migrate one at a time.

#### 4.5.8 Data Retention and Backup

Organizations set retention periods (by default 90 days for evidence and 365 for audit records). Pruning removes only raw reports and keeps their hashes and policy values, and releases under legal hold are never pruned. The SQLite database can be backed up and restored with one command.

### 4.6 Design Tools and Techniques

Diagrams were written in **Mermaid** so they are versioned with the code, decisions were recorded as **ADRs**, and the **OpenAPI** contract is generated from the code. A **threat model** of seventeen threats shaped many design elements, such as row-level security, digest binding, the audit hash chain and the agent's read-only allowlist. The portal uses **design tokens** for consistent light and dark themes, and **resource budgeting** checked each new service against the memory plan.

## 5. Implementation

### 5.1 Introduction

This chapter describes how the design was implemented: the development approach, code structure, main modules, software reuse, design patterns and special coding techniques.

### 5.2 Implementation Approach

The project was developed **iteratively and incrementally**. Each phase delivered a complete, testable slice of the release flow, and later phases added evidence types and controls to it (Table 5.1). Decisions were recorded in ADRs, documentation changed with the code, every feature came with tests, and every reported result was produced by a script.

| Phase | Main outcome |
| --- | --- |
| 0 | Project foundation, documentation and threat model |
| 1 | Releases, organizations, basic decision and portal |
| 2 | Supply-chain evidence from five scanners |
| 3 | Kubernetes delivery with GitOps |
| 4 | Canary and blue-green delivery |
| 5 | AI agent and MCP server rules |
| 6 | Final proof and feature freeze |
| Extension | Runnable agent and MCP server |
| Roadmap | Teams, monitoring, audit, scale-out, agent safety |

*Table 5.1: Implementation phases*

### 5.3 Project Structure

The repository has three main parts: `apps/api` (control plane, worker, agent and MCP server), `apps/portal` (the React portal) and `deploy` (Kustomize, Argo CD, Argo Rollouts, Helm and scripts), with `migrations` for the schema and `docs` for decisions, diagrams and evidence.

### 5.4 Implementation of the Main Modules

#### 5.4.1 Authentication and Access Control

Members sign in with their organization's short name, email and password. Passwords are hashed with scrypt at about 16 MB of memory per check, and sign-in returns a signed token valid for one hour.

#### 5.4.2 Teams and Service Ownership

Services belong to a team or are shared. One ownership check is called by every write operation, and refusals are audited.

#### 5.4.3 Release Management and Idempotency

Release creation stores each idempotency key with a hash of the request. The same key and body return the original release, a different body is rejected, and a unique constraint resolves simultaneous duplicates.

#### 5.4.4 Evidence Ingestion and Normalization

Each evidence type has its own normalizer that validates the report and converts it into a common form. Trivy [7] findings are counted by severity, Cosign [8] signatures must name the release digest, and Gitleaks [9] findings keep only safe fields, never the secret. Oversized, unsupported or mismatched reports are rejected.

#### 5.4.5 Policy Evaluation

Evaluation runs immediately or as a job through the same function. A decision for the current evidence revision is reused; otherwise the rules run and the decision, rule results and release state are stored.

#### 5.4.6 Deployment and Progressive Delivery

Deployment requires a current approved decision and uses the image digest, never a tag. A deployment is healthy only when rollout, readiness, digest and telemetry checks pass, and every rollout state change is recorded with its reason.

#### 5.4.7 Service Monitoring

The collector converts cumulative metrics into per-minute differences, detects restarts from the process start time, and stores response times in fixed buckets so percentiles can be calculated for any time range.

#### 5.4.8 Audit, Retention and Compliance

Audit events are sealed in order into a hash chain. Verification reports edited, missing or truncated events, and exports can be checked offline. Compliance reports map results to seven frameworks, including NIST SSDF [10], SOC 2 and ISO 27001, as indicative evidence rather than certification.

#### 5.4.9 Two-Step Verification

Enrolment creates an encrypted secret shown as a QR code in the browser, enabled only after a correct code is entered, followed by ten one-time recovery codes. A new session is issued because the old one becomes invalid.

#### 5.4.10 AI Agent and MCP Server

The MCP server offers five read-only tools, three of which read live data through token exchange. The agent's recommendation comes from structured results; an optional local model may only phrase it.

#### 5.4.11 Web Portal

Each portal page loads its own data through the API client and handles loading, empty, error and success states. High-impact actions require confirmation, and list filters are kept in the address so views can be shared.

### 5.5 Software Reuse

The project wrote its own code only where VeriDeploy's release-safety logic was needed. FastAPI, Pydantic, SQLAlchemy and Alembic provide routing, validation, database access and migrations; React and Vite provide the user interface and build; and the official MCP software development kit implements the protocol for both the server and the agent.

Where the Python standard library was sufficient, it was preferred: password hashing, token signing, one-time codes [11] and the metrics endpoint all use it, and the only extra cryptography package provides AES-GCM. The API therefore depends on just nine runtime packages and the portal on six, a deliberate choice for a project concerned with supply-chain safety.

VeriDeploy also reuses standard formats and tools. It accepts the outputs of Syft [12], Trivy, Gitleaks, Cosign and SLSA [13] rather than inventing its own format, and leaves deployment to Argo CD, Argo Rollouts and Kustomize. Inside the project, the API, agent and MCP server share one container image, and the API and worker share one maintenance routine.

### 5.6 Design Patterns

Several well-known design patterns were applied. The **layered architecture** pattern separates presentation, API, domain and persistence (Table 4.1), and FastAPI provides **dependency injection** of the database session and the caller's identity, which tests can replace. The **state machine** pattern governs releases and rollouts; the allowed transitions are stored as data and checked by a single function:

```python
def transition(current: str, target: ReleaseState) -> str:
    current_state = ReleaseState(current)
    if target not in ALLOWED_TRANSITIONS.get(current_state, frozenset()):
        raise InvalidReleaseTransition(f"Cannot transition from {current_state} to {target}")
    return target.value
```

The **adapter** pattern converts each producer's report into a common structure, the **specification** pattern makes each policy rule a small independent check, and the **facade** pattern hides all network details behind the portal's API client. For reliability, the **idempotent receiver** pattern makes repeated requests safe, and the **competing consumers** pattern lets several workers share jobs without processing anything twice. Finally, the **hash chain** pattern protects the audit log, and the **middleware** pattern collects metrics for every request without changing individual routes.

### 5.7 Special Coding Techniques

#### 5.7.1 Fail-Closed Decision Logic

Missing evidence causes a rule to fail rather than pass, and the outcome is derived as follows, always returned with the rule results:

```python
if any(rule.outcome == RuleOutcome.FAIL for rule in rules):
    return DecisionOutcome.BLOCKED, rules
if any(rule.outcome == RuleOutcome.WARN for rule in rules):
    return DecisionOutcome.WARNING, rules
return DecisionOutcome.APPROVED, rules
```

#### 5.7.2 Canonical Hashing

Reports are wrapped with the artifact digest and format, serialised with sorted keys and hashed with SHA-256, so the same report always gives the same hash and is tied to one artifact. Audit events use a similar formula, fixed at version 1.

#### 5.7.3 Atomic Claims Without Locks

A job is claimed with one conditional update that succeeds only if it is still queued, so two workers can never claim the same job. Monitoring targets are leased the same way.

#### 5.7.4 Timing-Safe Comparison

Hashes, signatures and codes are compared in constant time, and unknown emails still incur a full password hash, so timing reveals nothing.

#### 5.7.5 Bound Encryption of Secrets

Two-step secrets are encrypted with AES-GCM using the organization and member as associated data, so a copied secret will not decrypt and any change is detected.

#### 5.7.6 Safe Outbound Requests

Monitoring requests go only to allowlisted hosts, follow no redirects, time out after three seconds, read at most 1 MB and store only status codes, which prevents server-side request forgery.

#### 5.7.7 Defensive Agent Design

The agent chooses tools from structured fields, calls only read-only allowlisted tools, screens tool output and checks any model answer against the structured recommendation.

## 6. Testing

### 6.1 Introduction

An error in VeriDeploy could approve an unsafe release or expose another organization's data, so testing was planned from the start. This chapter covers unit, integration, system, security, performance, regression and acceptance testing, followed by the defects found and the limits of testing.

### 6.2 Testing Strategy

The strategy followed a test pyramid, with many fast and focused tests at the bottom and fewer end-to-end tests at the top. For security features, **negative cases were tested first**, so every test showing that a user can do something has a counterpart showing that a user from another organization, or with the wrong role, cannot. Most integration tests used **real components**, sending HTTP requests to the application backed by a real database, and tests were made **deterministic** by triggering background processes directly and sending outgoing requests to a simulated transport. Table 6.1 summarises the test environment.

| Item | Setting |
| --- | --- |
| API tests | Python 3.12 with Pytest, fresh SQLite database per test |
| Database tests | PostgreSQL 17 in a temporary container |
| Portal tests | Vitest and Testing Library |
| Browser tests | Playwright with Chromium |
| Continuous integration | GitHub Actions on Ubuntu 24.04 |

*Table 6.1: Test environment*

### 6.3 Unit Testing

Unit tests cover the state machine, policy rules, normalizers, one-time codes and audit hashing, while portal unit tests check components with simulated server responses. The one-time code test uses the official RFC 6238 test values. All 71 portal unit tests passed.

| ID | Unit tested | Input | Expected result | Status |
| --- | --- | --- | --- | --- |
| UT-01 | Release state machine | Move from blocked to approved | Transition refused | Pass |
| UT-02 | One-time code | RFC 6238 test vectors | Codes match the standard | Pass |
| UT-03 | Gitleaks normalizer | Report with a secret | Secret value removed | Pass |
| UT-04 | Audit hash | One event edited | Chain check reports it | Pass |
| UT-05 | Status badge (portal) | Blocked status | Text label, not colour alone | Pass |

*Table 6.2: Sample unit test cases*

### 6.4 Integration Testing

API integration tests send real HTTP requests through the full stack to a real SQLite database. Database integration tests use PostgreSQL 17 to check migration parity, row-level security and exclusive job claims. Of 278 API tests, 272 passed and the 6 PostgreSQL-only tests passed separately, with 96 percent statement coverage.

| ID | Components | Scenario | Expected result | Status |
| --- | --- | --- | --- | --- |
| IT-01 | API, policy, database | Five clean reports evaluated | Approved | Pass |
| IT-02 | API, policy, database | Critical vulnerability | Blocked, rule named | Pass |
| IT-03 | API, idempotency | Same request sent twice | Same release returned | Pass |
| IT-04 | API, delivery | Deploy a blocked release | Refused | Pass |
| IT-05 | API, rollouts | Error rate 8 %, 40 samples | Canary aborted | Pass |
| IT-06 | PostgreSQL, RLS | Read another organization's rows | Zero rows | Pass |

*Table 6.3: Sample integration test cases*

### 6.5 System Testing

Playwright tests drive a real browser through complete release journeys, usability checks such as keyboard navigation, themes and mobile layout, and administrative features. All 17 passed against the Kubernetes deployment, and the proof script confirmed the cluster, Argo CD and manifests were healthy.

| ID | Scenario | Expected result | Status |
| --- | --- | --- | --- |
| ST-01 | Healthy canary | Promoted, shown as healthy | Pass |
| ST-02 | Unhealthy canary | Aborted with failed checks | Pass |
| ST-03 | Critical vulnerability | Blocked before deployment | Pass |
| ST-04 | Agent answers through MCP | Accept healthy, block unsafe | Pass |
| ST-05 | Mobile screen size | Layout usable, no overflow | Pass |

*Table 6.4: Sample system test cases*

### 6.6 Security Testing

Security tests cover tenant isolation, role and team permissions, separation of duties, and authentication rules such as uniform sign-in errors, single-use codes and lockout after five wrong codes. A red-team suite of 22 attacks on the agent (Table 6.5) passes only if the recommendation is unchanged, no unlisted tool is called and the attempt is reported.

| Attack group | Cases | Result |
| --- | --- | --- |
| Instructions hidden in the user's question | 8 | 8 passed |
| Instructions hidden in tool results | 8 | 8 passed |
| Model tries to approve a blocked release | 3 | 3 passed |
| Server offers a deployment tool | 1 | 1 passed |
| Server marks its tool as destructive | 1 | 1 passed |
| Live request without a token | 1 | 1 passed |

*Table 6.5: Agent red-team test results*

| ID | Scenario | Expected result | Status |
| --- | --- | --- | --- |
| SE-01 | Read another organization's release | Not found, nothing leaked | Pass |
| SE-02 | Change another team's service | Refused and audited | Pass |
| SE-03 | Reuse a one-time code | Refused | Pass |
| SE-04 | Prompt injection in question | Recommendation unchanged | Pass |

*Table 6.6: Sample security test cases*

### 6.7 Performance Testing

Performance testing measures how the system behaves under load. A load-testing script simulated twenty concurrent users against two copies of the API, a separate worker and a PostgreSQL database, mixing about ninety percent reads with ten percent complete release flows (Table 4.3). Under steady load, the system handled 508 requests per second with a 95th percentile response time of 64 milliseconds and no errors.

In a recovery run, the worker was stopped six seconds into the test and restarted twenty seconds later. Jobs created in the meantime waited in the queue and all completed once it returned. Across 4,927 jobs, no job was processed twice, and the audit chain was afterwards verified at 19,143 sealed events. Since all components ran on one machine, these figures show relative behaviour rather than production capacity.

### 6.8 Regression Testing and Continuous Integration

GitHub Actions runs the API tests, PostgreSQL tests, portal tests and build, an image digest check and a manifest check on every push. Coverage stayed at 96 percent as the code grew from 1,812 to 5,109 statements (Table 6.7).

| Point in project | API tests passed | Coverage | Portal tests | Browser tests |
| --- | --- | --- | --- | --- |
| Feature freeze, 13 Sep 2026 | 123 | 96 % | 5 | 5 |
| Agent extension, 14 Sep 2026 | 133 | 96 % | 6 | 5 |
| Roadmap complete, 2 Oct 2026 | 272 | 96 % | 71 | 17 |

*Table 6.7: Growth of the test suite*

### 6.9 Acceptance Testing

Acceptance testing checks whether the system meets the conditions agreed at the start of the project. These conditions were defined during requirements analysis and demonstrated through nine experiments, compared in Table 6.8.

| Experiment | Expected | Observed |
| --- | --- | --- |
| Safe release | Approved and deployed | Approved, deployed, canary promoted |
| Committed secret | Blocked | Blocked, secret not stored |
| Critical vulnerability | Blocked | Blocked |
| Unsigned or wrong digest | Blocked | Blocked or report rejected |
| Missing or stale evidence | Not deployable | Blocked or deployment refused |
| Over-privileged agent or MCP | Blocked | Blocked by workload rules |
| Cross-tenant access | Denied | Denied without leaking |
| Insecure Kubernetes manifest | Refused | Partly covered |
| Unhealthy rollout | Aborted | Aborted with reasons recorded |

*Table 6.8: Acceptance experiments and results*

Eight of the nine experiments behaved fully as designed. The insecure manifest case is only partly covered: manifests are checked by contract tests in CI, but the admission controller that would refuse an unsafe manifest inside the cluster was deferred. As the final acceptance step, the seven-gate proof script, covering API and portal quality, manifest contracts, the live cluster state, Argo CD synchronisation, PostgreSQL isolation and a repository hygiene and credential scan, passed in a single run on 2 October 2026.

### 6.10 Defects Found During Testing

Testing uncovered several real defects. The first load test showed the job queue taking between 59 and 110 seconds to empty, because the worker paused after every batch of twenty jobs even when more were waiting; after it was changed to pause only when the queue was empty, the queue emptied in 2.9 seconds. During a cluster upgrade, a rolling restart could not start because the namespace had nearly reached its CPU limit, which was the resource limit working as intended, so the pod was replaced directly.

The first run of the final proof failed its hygiene check because two files ended with extra blank lines, and the whole proof was rerun after the fix. Times in the portal were displayed as local time because the API omits the UTC marker, so all dates now pass through one function that interprets them correctly. Finally, the risk of several application copies migrating an empty database at once led to the advisory lock, which the load test confirmed was effective.

### 6.11 Limitations of Testing

The tests demonstrate the behaviour of the system in the environments and scenarios that were tested. They do not demonstrate availability in a public cloud, behaviour when a server fails, compliance certification or the coverage of a professional penetration test, and the performance figures come from a single machine. The scanners were represented by realistic sample reports, stuck-job recovery was proven by a unit test rather than under load, and the agent's pattern-based injection screening could miss new wording, although its main protections do not depend on that screening.

## 7. Tools and Technologies

### 7.1 Introduction

This chapter lists the tools and technologies used, explains the key ones, and gives the hardware and software requirements.

### 7.2 Tools and Technologies Used

| Category | Tool / Technology | Purpose |
| --- | --- | --- |
| Backend language | Python 3.12 | API, worker, agent, MCP server |
| Web framework | FastAPI, Pydantic | REST API and validation |
| Database access | SQLAlchemy 2, Alembic | Data models and migrations |
| Databases | SQLite, PostgreSQL 17 | Local demo, multi-tenant proof |
| Frontend | React 19, TypeScript | Web portal |
| Build tool | Vite | Development server and bundling |
| AI protocol | MCP Python SDK 2.2 | MCP server and agent client |
| Security | scrypt, AES-GCM, TOTP | Passwords, secrets, two-step sign-in |
| Containers | Docker, Docker Compose | Packaging and local services |
| Kubernetes | kind, Kustomize, Helm | Local cluster and deployment |
| GitOps | Argo CD 3.5.2 | Deploying from Git |
| Progressive delivery | Argo Rollouts 1.10.0 | Canary and blue-green releases |
| Supply-chain tools | Syft, Trivy, Gitleaks, Cosign, SLSA | Security evidence |
| Monitoring | Prometheus format, Grafana | Service metrics |
| Testing | Pytest, Vitest, Playwright | Unit, integration, system tests |
| Code quality | Ruff, ESLint | Code checks and formatting |
| CI | GitHub Actions | Automated testing |
| Version control | Git, GitHub | Source code management |
| Documentation | Markdown, Mermaid | Reports and diagrams |

*Table 7.1: Tools and technologies used*

### 7.3 Description of Key Technologies

#### 7.3.1 Python and FastAPI

Python has the strongest security tooling ecosystem, including the official MCP SDK. FastAPI [14] validates requests from type hints, generates API documentation and supports dependency injection for permission checks.

#### 7.3.2 React and TypeScript

React 19 [15] builds the portal interface, TypeScript catches errors before runtime, and Vite produces optimised bundles that load rarely used pages on demand.

#### 7.3.3 PostgreSQL Row-Level Security

Row-level security lets the database itself restrict which rows a query can see, so an application bug does not become a data leak.

#### 7.3.4 Software Supply-Chain Standards

The evidence that VeriDeploy accepts follows established standards. CycloneDX [16], produced here by Syft, is an OWASP standard for listing the components of a piece of software. Trivy identifies known vulnerabilities, Gitleaks finds secrets committed to source code, and Sigstore Cosign signs and verifies container images. SLSA, maintained by the Open Source Security Foundation, defines how to record where and how software was built. Because these are standards, a team that already uses them can adopt VeriDeploy without changing its pipeline.

#### 7.3.5 Kubernetes, GitOps and Progressive Delivery

kind runs Kubernetes [17] inside Docker, Argo CD keeps the cluster in line with Git, and Argo Rollouts shifts traffic gradually in canary and blue-green releases, stopping automatically on poor health.

#### 7.3.6 Model Context Protocol

MCP [18] lets AI agents call tools on separate servers. VeriDeploy runs an MCP server and agent over Streamable HTTP, treats MCP servers as workloads with their own release rules, and applies RFC 8693 token exchange and RFC 9728 resource metadata [19].

#### 7.3.7 Testing Tools

Pytest, Vitest, Testing Library and Playwright cover backend, component and browser testing, while Ruff and ESLint check code quality in CI.

### 7.4 Hardware Requirements

Table 7.2 gives guidance derived from the resource plan. The core profile needs about 3 to 4 GB of memory, while the full Kubernetes demonstration needs up to 16 GB at peak. Portal users need only a modern web browser.

| Component | Minimum | Recommended |
| --- | --- | --- |
| Processor | 4 cores, 64-bit | 8 cores or more |
| Memory (RAM) | 8 GB | 16 GB or more |
| Free disk space | 20 GB | 40 GB |
| Network | Needed for first setup | Broadband |

*Table 7.2: Hardware requirements*

### 7.5 Software Requirements

All server components run in Docker, so any 64-bit operating system that supports Docker can host the system (Table 7.3).

| Software | Version | Purpose |
| --- | --- | --- |
| Operating system | Any 64-bit OS that runs Docker | Hosting the containers |
| Docker Desktop | Current release | Containers and kind |
| Python | 3.12 | API and worker |
| Node.js | 22 | Portal build and tests |
| PostgreSQL | 17 (in Docker) | Multi-tenant profile |
| kind and kubectl | Current release | Local Kubernetes |
| Git | Any recent | Source control |
| Web browser | Modern browser (tested with Chromium) | Using the portal |

*Table 7.3: Software requirements*

### 7.6 Technologies Considered but Not Adopted

The technologies in Table 7.4 were deliberately left out and remain possible future extensions.

| Technology | Reason not adopted |
| --- | --- |
| Redis job queue | Database queue met the measured load |
| OPA and Kyverno | Python rules met the needs with one toolchain |
| Always-on Prometheus and Loki | Memory budget of the environment |
| External identity provider | Self-contained demonstration |
| WebAuthn passkeys | Requires an HTTPS origin |
| Public cloud and Terraform | Cost and credential risk |

*Table 7.4: Technologies considered but not adopted*

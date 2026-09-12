# Project Definition

## Final Title

**VeriDeploy: Evidence-Driven DevSecOps Release Safety for Cloud-Native and Agentic Workloads**

## Purpose and Problem

Modern pipelines deploy quickly, but speed does not prove that a release is safe. Security scans, SBOMs, signatures, policy checks, deployment health, and approvals are scattered across tools. Teams can release vulnerable, unsigned, misconfigured, over-privileged, or unstable workloads without one explainable decision point.

VeriDeploy turns those signals into a traceable release case. It collects evidence, evaluates tenant-specific policies, explains risk, controls promotion, and preserves an audit trail. Its intended outcome is fewer unsafe releases reaching production-like environments and faster, evidence-backed review when a release is blocked.

## Abstract

VeriDeploy is a multi-tenant, evidence-driven DevSecOps platform for evaluating and controlling releases of cloud-native applications, AI agents, and Model Context Protocol servers. It consolidates source provenance, software bills of materials, vulnerability findings, secret checks, artifact signatures, policy results, approvals, and deployment-health signals. The platform evaluates this evidence against configurable policies and produces an explainable outcome: approved, approved with warnings, or blocked.

The system will be demonstrated locally using containerized workloads and Kubernetes-compatible delivery workflows, keeping it affordable and reproducible. A portal and API will provide tenant-scoped project management, release submission, evidence inspection, decision explanations, audit history, and deployment status. The final demo will compare a safe release with unsafe and unhealthy releases, showing pre-deployment prevention and metrics-driven rollback while retaining proof for academic review.

## Objectives

1. Create one evidence model for applications, AI agents, and MCP servers.
2. Detect unsafe release conditions before promotion.
3. Produce explainable decisions without concealing failed controls.
4. Preserve a tenant-scoped, tamper-evident audit history.
5. Demonstrate rolling, blue-green, and canary delivery with rollback controls.
6. Present security and operational evidence through a portal.
7. Run mostly on free, local infrastructure.
8. Generate reproducible documentation and proof for every review.

## MVP Scope

- Logical multi-tenancy and role-based access
- Project, workload, and release management
- SBOM, vulnerability, secret, signature, and policy evidence
- Explainable release decision and risk summary
- Manual approval for configured cases
- Audit trail and evidence report
- FastAPI sample workload
- Local container and Kubernetes demonstration
- Successful, blocked, and automatically rolled-back scenarios

## Non-Goals for the MVP

- A commercial CI/CD replacement
- Separate infrastructure per tenant
- Every cloud provider
- Custom vulnerability research or malware detection
- Training a machine-learning risk model
- Autonomous production changes without policy and human controls

## Proposed System

A web portal calls a FastAPI control plane. The control plane stores tenant, workload, release, evidence, decision, approval, deployment, and audit data in PostgreSQL. Workers orchestrate scanners and policy evaluators. GitHub Actions produces build evidence; local Kubernetes demonstrates controlled delivery. Prometheus and OpenTelemetry provide health evidence, and Grafana visualizes behavior.

## Final Demo

A tenant registers a workload, submits a release, inspects evidence, and receives an explainable decision. A safe version passes through canary deployment. An unsafe version is blocked by evidence or policy. A faulty version produces health degradation and automatic rollback. The portal shows the tenant-scoped audit trail and exportable evidence.


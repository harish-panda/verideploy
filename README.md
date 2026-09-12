# VeriDeploy

**Evidence-Driven DevSecOps Release Safety for Cloud-Native and Agentic Workloads**

VeriDeploy is a final-semester project focused on preventing unsafe releases of cloud-native applications, AI agents, and MCP servers. It will combine automated security evidence, explainable release decisions, GitOps deployment, Kubernetes policy enforcement, progressive delivery, observability, and recovery.

## Initial project goals

- Build and verify immutable container artifacts.
- Detect secrets, vulnerabilities, and insecure configurations before release.
- Generate SBOM and provenance evidence tied to the artifact digest.
- Produce an explainable PASS or FAIL decision with the custom `rtctl` engine.
- Promote approved releases through GitOps to a local Kubernetes cluster.
- Enforce workload and release policies independently at admission time.
- Demonstrate blue-green deployment, failure prevention, and Git-based rollback.
- Extend the platform to small AI-agent and MCP-server workloads.

## Current status

Repository initialized. Architecture and implementation scaffolding will be added incrementally.

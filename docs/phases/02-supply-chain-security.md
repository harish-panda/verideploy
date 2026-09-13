# Phase 2 - Supply-Chain Security Evidence

## Goal

Replace synthetic evidence with reproducible CI evidence. The control plane accepts
scanner-native reports, validates their producer metadata, binds each report to the
immutable release digest, stores a redacted normalized view, and evaluates a versioned
policy.

## Deliverables

GitHub Actions, CycloneDX SBOM ingestion with Syft, Trivy vulnerability ingestion,
Gitleaks secret ingestion, Cosign signature verification, SLSA v1 provenance verification,
evidence integrity metadata, deterministic evidence bundles, and versioned security policies.

## Implemented contract

- `POST /api/v1/releases/{release_id}/evidence/sbom` accepts Syft CycloneDX JSON 1.5/1.6.
- `POST /api/v1/releases/{release_id}/evidence/vulnerabilities` accepts Trivy JSON.
- `POST /api/v1/releases/{release_id}/evidence/secrets` accepts Gitleaks JSON and never stores secret or match fields.
- `POST /api/v1/releases/{release_id}/evidence/signature` accepts a Cosign verification result.
- `POST /api/v1/releases/{release_id}/evidence/provenance` accepts an in-toto SLSA v1 statement.
- Every normalized report records its subject digest, report format, schema version, tool version, content hash and `integrity_verified` flag.
- The `phase2-v1` policy blocks missing, unbound, unsigned, unprovenanced, critical-vulnerability and secret-bearing releases.
- `GET /api/v1/releases/{release_id}/evidence-bundle` returns a deterministic, hashed decision bundle only after the current evidence revision has been evaluated.

## CI evidence path

The default `supply-chain-contract` job in `.github/workflows/ci.yml` is read-only. It
builds the API image, checks its immutable SHA-256 identity and runs all scanner-report,
artifact-binding, policy-blocking and bundle tests. It deliberately does not upload
SBOMs, scan output or signatures, and does not request OIDC credentials.

Real Syft, Trivy, Gitleaks and Cosign commands are documented in
`docs/operations/SUPPLY-CHAIN-CI.md` for a local presentation run. GitHub's first-party
attestation action is an optional public-repository integration and is not enabled by
default because it requires write permissions and external metadata retention.

## Exit Criteria

A deliberately vulnerable, unsigned, or secret-containing release is blocked with an exact explanation tied to its artifact.

## Proof

CI contract run, scanner fixtures, signature/provenance results, policy tests, and a
blocked evidence bundle. The reproducible local proof command is:

```bash
.venv/bin/pytest apps/api/tests/test_supply_chain_sbom.py \
  apps/api/tests/test_supply_chain_reports.py -q
```

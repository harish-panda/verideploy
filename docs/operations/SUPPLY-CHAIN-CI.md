# Phase 2 supply-chain CI runbook

The default GitHub Actions workflow is deliberately read-only. Its
`supply-chain-contract` job builds the API image, verifies that Docker assigned an
immutable SHA-256 image identity, and runs the complete scanner-report, artifact-binding,
policy-blocking and deterministic-bundle test suite. It does not upload SBOMs, secret
scan output or signatures and it does not request OIDC credentials.

## Local scanner evidence

When you want real producer output for a presentation or report, create an ignored
`artifacts/` directory and run the tools against the same immutable image. Keep the
resulting files local unless you have reviewed the destination and retention policy.

```bash
mkdir -p artifacts
docker build --tag verideploy-api:local .

# Syft: CycloneDX 1.6 SBOM consumed by the SBOM endpoint
syft verideploy-api:local --output cyclonedx-json=artifacts/verideploy-api.cdx.json

# Trivy: JSON vulnerability report consumed by the vulnerability endpoint
trivy image --format json --output artifacts/trivy.json verideploy-api:local

# Gitleaks: redacted JSON report; never commit this file
gitleaks detect --redact --report-format json --report-path artifacts/gitleaks.json --exit-code 0

# Cosign: ephemeral local proof for the evidence file, not a production trust root
COSIGN_PASSWORD='' cosign generate-key-pair
COSIGN_PASSWORD='' cosign sign-blob --yes --key cosign.key \
  --output-signature artifacts/verideploy-api.cdx.sig artifacts/verideploy-api.cdx.json
COSIGN_PASSWORD='' cosign verify-blob --key cosign.pub \
  --signature artifacts/verideploy-api.cdx.sig artifacts/verideploy-api.cdx.json
rm -f cosign.key cosign.pub
```

Post the JSON reports to their release-specific endpoints with the exact image digest
from `docker image inspect`. VeriDeploy computes the canonical report hash and rejects a
report whose subject digest differs from the release artifact.

## Optional GitHub attestation

GitHub's first-party `actions/attest@v4` can create provenance for a file or a published
container image. Enable it only after confirming that the repository is public (GitHub
Free does not provide private-repository attestations), reviewing the `id-token` and
`attestations` permissions, and deciding where the attestation metadata may be retained.
This project keeps that write-enabled integration out of the default workflow.

## Verification

```bash
.venv/bin/pytest apps/api/tests/test_supply_chain_sbom.py \
  apps/api/tests/test_supply_chain_reports.py -q
```

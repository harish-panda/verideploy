import base64
import hashlib
import hmac
import json
import time

import pytest


def encode_segment(value: dict) -> str:
    encoded = json.dumps(value, separators=(",", ":"), sort_keys=True).encode()
    return base64.urlsafe_b64encode(encoded).rstrip(b"=").decode()


def bearer_token(
    tenant_id: str,
    *,
    role: str = "developer",
    issuer: str = "https://local.verideploy.test",
    audience: str = "verideploy-api",
    expires_at: int | None = None,
    secret: str = "local-development-secret-change-me",
) -> str:
    header = encode_segment({"alg": "HS256", "typ": "JWT"})
    payload = encode_segment(
        {
            "iss": issuer,
            "aud": audience,
            "sub": "oidc-user",
            "tenant_id": tenant_id,
            "role": role,
            "exp": expires_at or int(time.time()) + 300,
        }
    )
    signing_input = f"{header}.{payload}"
    signature = hmac.new(secret.encode(), signing_input.encode(), hashlib.sha256).digest()
    encoded_signature = base64.urlsafe_b64encode(signature).rstrip(b"=").decode()
    return f"{signing_input}.{encoded_signature}"


def test_valid_bearer_identity_can_access_tenant(client, tenant):
    response = client.post(
        "/api/v1/projects",
        headers={"Authorization": f"Bearer {bearer_token(tenant['id'])}"},
        json={"slug": "oidc", "name": "OIDC", "repository_url": "https://example.com/oidc"},
    )
    assert response.status_code == 201
    assert response.json()["tenant_id"] == tenant["id"]


@pytest.mark.parametrize(
    "token",
    [
        "malformed",
        bearer_token("tenant", issuer="https://attacker.invalid"),
        bearer_token("tenant", audience="another-api"),
        bearer_token("tenant", expires_at=1),
        bearer_token("tenant", secret="wrong-secret"),
    ],
)
def test_invalid_bearer_tokens_are_rejected(client, token):
    response = client.get(
        "/api/v1/audit-events",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_viewer_can_read_but_cannot_mutate(client, tenant):
    headers = {"Authorization": f"Bearer {bearer_token(tenant['id'], role='viewer')}"}
    assert client.get("/api/v1/audit-events", headers=headers).status_code == 200
    response = client.post(
        "/api/v1/projects",
        headers=headers,
        json={"slug": "denied", "name": "Denied", "repository_url": "https://example.com/no"},
    )
    assert response.status_code == 403


def test_ci_identity_cannot_change_project_registry(client, tenant):
    headers = {"Authorization": f"Bearer {bearer_token(tenant['id'], role='ci_identity')}"}
    response = client.post(
        "/api/v1/projects",
        headers=headers,
        json={"slug": "ci", "name": "CI", "repository_url": "https://example.com/ci"},
    )
    assert response.status_code == 403


def test_unknown_token_role_is_rejected(client, tenant):
    response = client.get(
        "/api/v1/audit-events",
        headers={"Authorization": f"Bearer {bearer_token(tenant['id'], role='superuser')}"},
    )
    assert response.status_code == 401

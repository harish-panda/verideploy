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


@pytest.fixture
def production_environment(monkeypatch):
    """Re-resolve settings as a non-development deployment for one test."""
    from verideploy.config import get_settings

    monkeypatch.setenv("VERIDEPLOY_ENVIRONMENT", "production")
    get_settings.cache_clear()
    yield
    monkeypatch.undo()
    get_settings.cache_clear()


OWNER_PASSWORD = "correct-horse-battery"
BOOTSTRAP = {"slug": "verideploy", "email": "admin@verideploy.local"}


def login(client, slug="acme", email="owner@acme.test", password=OWNER_PASSWORD):
    return client.post(
        "/api/v1/auth/login",
        json={"tenant_slug": slug, "email": email, "password": password},
    )


def bearer(session):
    return {"Authorization": f"Bearer {session['access_token']}"}


@pytest.fixture
def platform_admin(client):
    from verideploy.config import DEFAULT_BOOTSTRAP_PASSWORD

    response = login(client, BOOTSTRAP["slug"], BOOTSTRAP["email"], DEFAULT_BOOTSTRAP_PASSWORD)
    assert response.status_code == 200, response.text
    return response.json()


def create_organization(client, admin, slug="acme", email="Owner@Acme.test", password=None):
    return client.post(
        "/api/v1/organizations",
        headers=bearer(admin),
        json={
            "name": "Acme Platform",
            "slug": slug,
            "admin_name": "Acme Owner",
            "admin_email": email,
            "admin_password": password or OWNER_PASSWORD,
        },
    )


@pytest.fixture
def owner(client, platform_admin):
    created = create_organization(client, platform_admin)
    assert created.status_code == 201, created.text
    response = login(client)
    assert response.status_code == 200, response.text
    return response.json()


def test_development_seeds_a_platform_admin_with_default_credentials(client, platform_admin):
    assert platform_admin["role"] == "platform_admin"
    assert platform_admin["tenant_slug"] == "verideploy"
    assert platform_admin["tenant_name"] == "VeriDeploy Platform"


def test_bootstrap_is_idempotent(client):
    from verideploy.database import SessionLocal
    from verideploy.domain.service import ensure_bootstrap_admin

    with SessionLocal() as session:
        assert ensure_bootstrap_admin(session) is False


def test_bootstrap_password_rules_outside_development():
    from verideploy.config import DEFAULT_BOOTSTRAP_PASSWORD, Settings

    assert Settings(environment="development").bootstrap_password() == DEFAULT_BOOTSTRAP_PASSWORD
    assert Settings(environment="production").bootstrap_password() is None
    public_default = Settings(
        environment="production", bootstrap_admin_password=DEFAULT_BOOTSTRAP_PASSWORD
    )
    assert public_default.bootstrap_password() is None
    chosen = Settings(environment="production", bootstrap_admin_password="an-operator-secret")
    assert chosen.bootstrap_password() == "an-operator-secret"


def test_platform_admin_creates_an_organization_with_its_first_admin(client, platform_admin, owner):
    assert owner["role"] == "tenant_admin"
    assert owner["tenant_slug"] == "acme"
    assert owner["actor_id"] == "owner@acme.test"
    slugs = [
        org["slug"]
        for org in client.get("/api/v1/organizations", headers=bearer(platform_admin)).json()
    ]
    assert slugs == ["verideploy", "acme"]


def test_only_platform_admins_create_organizations(client, owner):
    assert create_organization(client, owner, slug="rogue").status_code == 403
    assert client.get("/api/v1/organizations", headers=bearer(owner)).status_code == 403
    anonymous = client.post("/api/v1/tenants", json={"slug": "anon", "name": "Anonymous"})
    assert anonymous.status_code == 401
    as_admin = client.post(
        "/api/v1/tenants", headers=bearer(owner), json={"slug": "anon", "name": "Anonymous"}
    )
    assert as_admin.status_code == 403
    assert client.post("/api/v1/auth/signup", json={}).status_code in (404, 405)


def test_organization_creation_rejects_a_taken_slug_and_a_short_password(
    client, platform_admin, owner
):
    assert create_organization(client, platform_admin).status_code == 409
    weak = create_organization(client, platform_admin, slug="other", password="short")
    assert weak.status_code == 422


def test_login_with_the_right_password_authorizes_requests(client, owner):
    response = login(client, email="  OWNER@acme.test ")
    assert response.status_code == 200, response.text
    session = response.json()
    assert session["role"] == "tenant_admin"

    project = client.post(
        "/api/v1/projects",
        headers=bearer(session),
        json={"slug": "signed-in", "name": "Signed In", "repository_url": "https://example.com/s"},
    )
    assert project.status_code == 201
    assert project.json()["tenant_id"] == owner["tenant_id"]


@pytest.mark.parametrize(
    "overrides",
    [
        {"password": "wrong-password-entirely"},
        {"email": "nobody@acme.test"},
        {"slug": "no-such-tenant"},
    ],
)
def test_login_failures_are_indistinguishable(client, owner, overrides):
    response = login(client, **overrides)
    assert response.status_code == 401
    assert response.json()["detail"] == {
        "code": "invalid_credentials",
        "message": "Invalid organization, email or password.",
    }


def test_login_works_outside_development(client, owner, production_environment):
    assert login(client).status_code == 200


def test_password_is_never_stored_or_returned_in_plain_text(client, owner):
    from verideploy.database import SessionLocal
    from verideploy.domain.models import User

    with SessionLocal() as session:
        stored = session.query(User).filter(User.email == "owner@acme.test").one()
    assert stored.password_hash.startswith("scrypt$")
    assert OWNER_PASSWORD not in stored.password_hash

    users = client.get("/api/v1/users", headers=bearer(owner)).json()
    assert all("password" not in key for user in users for key in user)


def test_users_change_their_own_password(client, owner):
    change = {"current_password": OWNER_PASSWORD, "new_password": "a-brand-new-passphrase"}
    wrong = {**change, "current_password": "not-my-password"}
    assert (
        client.post("/api/v1/auth/password", headers=bearer(owner), json=wrong).status_code == 400
    )
    same = {**change, "new_password": OWNER_PASSWORD}
    assert client.post("/api/v1/auth/password", headers=bearer(owner), json=same).status_code == 400
    response = client.post("/api/v1/auth/password", headers=bearer(owner), json=change)
    assert response.status_code == 204
    assert login(client).status_code == 401
    assert login(client, password="a-brand-new-passphrase").status_code == 200


def test_password_change_requires_a_password_account(client, headers):
    change = {"current_password": "anything", "new_password": "a-brand-new-passphrase"}
    response = client.post("/api/v1/auth/password", headers=headers, json=change)
    assert response.status_code == 404


def test_non_development_startup_refuses_the_default_signing_secret():
    from verideploy.config import Settings

    with pytest.raises(RuntimeError, match="HS256_SECRET"):
        Settings(environment="production").assert_safe_for_environment()
    # The MCP client secret used for token exchange must be rotated too (ADR 0030).
    with pytest.raises(RuntimeError, match="MCP_CLIENT_SECRET"):
        Settings(
            environment="production", oidc_hs256_secret="rotated"
        ).assert_safe_for_environment()
    # So must the key that encrypts TOTP secrets at rest (ADR 0033).
    with pytest.raises(RuntimeError, match="MFA_ENCRYPTION_KEY"):
        Settings(
            environment="production", oidc_hs256_secret="rotated", mcp_client_secret="rotated-mcp"
        ).assert_safe_for_environment()
    Settings(
        environment="production",
        oidc_hs256_secret="rotated",
        mcp_client_secret="rotated-mcp",
        mfa_encryption_key="cm90YXRlZC1rZXktZm9yLXByb2R1Y3Rpb24tMzJieXQ=",
    ).assert_safe_for_environment()
    Settings(environment="development").assert_safe_for_environment()


def test_tenant_admin_adds_members_whose_role_is_enforced(client, owner):
    created = client.post(
        "/api/v1/users",
        headers=bearer(owner),
        json={
            "email": "viewer@acme.test",
            "display_name": "Read Only",
            "password": "viewer-password-123",
            "role": "viewer",
        },
    )
    assert created.status_code == 201, created.text
    assert created.json()["created_by"] == "owner@acme.test"

    viewer = login(client, email="viewer@acme.test", password="viewer-password-123").json()
    assert viewer["role"] == "viewer"
    denied = client.post(
        "/api/v1/projects",
        headers=bearer(viewer),
        json={"slug": "viewer", "name": "Viewer", "repository_url": "https://example.com/v"},
    )
    assert denied.status_code == 403
    assert client.get("/api/v1/users", headers=bearer(viewer)).status_code == 403
    assert client.get("/api/v1/releases", headers=bearer(viewer)).status_code == 200


def test_member_management_rejects_duplicates_and_platform_roles(client, owner):
    member = {"email": "dev@acme.test", "display_name": "Dev", "password": "developer-pass-1"}
    assert client.post("/api/v1/users", headers=bearer(owner), json=member).status_code == 201
    assert client.post("/api/v1/users", headers=bearer(owner), json=member).status_code == 409
    escalation = {**member, "email": "root@acme.test", "role": "platform_admin"}
    assert client.post("/api/v1/users", headers=bearer(owner), json=escalation).status_code == 422


def test_users_are_isolated_between_tenants(client, platform_admin, owner):
    create_organization(client, platform_admin, slug="globex", email="owner@globex.test")
    other = login(client, slug="globex", email="owner@globex.test").json()
    emails = [user["email"] for user in client.get("/api/v1/users", headers=bearer(other)).json()]
    assert emails == ["owner@globex.test"]
    # The same email in another tenant is a different account with its own password.
    assert login(client, slug="globex", email="owner@acme.test").status_code == 401


def test_logins_are_recorded_in_the_audit_trail(client, owner):
    login(client, password="wrong-password-entirely")
    session = login(client).json()
    events = client.get("/api/v1/audit-events", headers=bearer(session)).json()
    outcomes = {(event["action"], event["outcome"]) for event in events}
    assert ("auth.login_failed", "failure") in outcomes
    assert ("auth.login", "success") in outcomes
    assert ("organization.created", "success") in outcomes


def test_auth_me_requires_an_identity(client):
    assert client.get("/api/v1/auth/me").status_code == 401

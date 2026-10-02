"""Two-step sign-in: enrollment, recovery codes, lockout, policy and delegation (ADR 0033)."""

import base64
import json

import pytest
from sqlalchemy import select
from verideploy.config import DEFAULT_BOOTSTRAP_PASSWORD, get_settings
from verideploy.database import SessionLocal
from verideploy.domain.models import User
from verideploy.security import secret_box, totp
from verideploy.security.tokens import sign_hs256_token

PASSWORD = "correct-horse-battery"


def login(client, email="owner@acme.test", password=PASSWORD, slug="acme"):
    return client.post(
        "/api/v1/auth/login", json={"tenant_slug": slug, "email": email, "password": password}
    )


def auth(session):
    return {"Authorization": f"Bearer {session['access_token']}"}


def claims_of(token):
    payload = token.split(".")[1]
    return json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))


def next_code(secret, offset=0):
    return totp.code_at(secret, totp.current_step() + offset)


@pytest.fixture
def owner(client):
    platform = login(client, "admin@verideploy.local", DEFAULT_BOOTSTRAP_PASSWORD, "verideploy")
    created = client.post(
        "/api/v1/organizations",
        headers=auth(platform.json()),
        json={
            "name": "Acme",
            "slug": "acme",
            "admin_name": "Acme Owner",
            "admin_email": "owner@acme.test",
            "admin_password": PASSWORD,
        },
    )
    assert created.status_code == 201, created.text
    return login(client).json()


def add_member(client, admin_session, email="dev@acme.test", role="developer"):
    created = client.post(
        "/api/v1/users",
        headers=auth(admin_session),
        json={
            "email": email,
            "display_name": email.split("@")[0],
            "password": PASSWORD,
            "role": role,
        },
    )
    assert created.status_code == 201, created.text
    return created.json()


def enroll(client, session):
    """Turn two-step sign-in on; returns the secret, recovery codes and the new session."""
    setup = client.post("/api/v1/auth/mfa/setup", headers=auth(session))
    assert setup.status_code == 200, setup.text
    secret = setup.json()["secret"]
    enabled = client.post(
        "/api/v1/auth/mfa/enable", headers=auth(session), json={"code": next_code(secret)}
    )
    assert enabled.status_code == 200, enabled.text
    return secret, enabled.json()["recovery_codes"], enabled.json()["session"]


def complete(client, email, code):
    challenge = login(client, email=email).json()
    assert challenge["mfa_required"] is True and "access_token" not in challenge
    return client.post(
        "/api/v1/auth/mfa/verify", json={"mfa_token": challenge["mfa_token"], "code": code}
    )


def test_totp_matches_the_rfc_6238_vectors():
    secret = base64.b32encode(b"12345678901234567890").decode()
    for at, expected in ((59, "94287082"), (1111111109, "07081804"), (2000000000, "69279037")):
        assert totp.code_at(secret, at // 30, digits=8) == expected
    step = totp.match(secret, totp.code_at(secret, 1), last_step=None, at=59)
    assert step == 1
    # A used code, a far-off code and malformed input are all refused.
    assert totp.match(secret, totp.code_at(secret, 1), last_step=1, at=59) is None
    assert totp.match(secret, totp.code_at(secret, 5), last_step=None, at=59) is None
    assert totp.match(secret, "12ab56", last_step=None, at=59) is None


def test_secrets_are_sealed_and_bound_to_their_owner():
    key = get_settings().mfa_encryption_key
    sealed = secret_box.seal("JBSWY3DPEHPK3PXP", key=key, context="tenant:user-1")
    assert sealed.startswith("v1.") and "JBSWY3DPEHPK3PXP" not in sealed
    assert secret_box.open_sealed(sealed, key=key, context="tenant:user-1") == "JBSWY3DPEHPK3PXP"
    with pytest.raises(secret_box.SecretBoxError):
        secret_box.open_sealed(sealed, key=key, context="tenant:user-2")


def test_enrollment_then_sign_in_needs_the_second_step(client, owner):
    status = client.get("/api/v1/auth/mfa", headers=auth(owner)).json()
    assert status == {
        "enabled": False,
        "enabled_at": None,
        "recovery_codes_remaining": 0,
        "required_by_organization": False,
    }
    setup = client.post("/api/v1/auth/mfa/setup", headers=auth(owner)).json()
    # Asking again, from a second tab say, shows the same secret rather than replacing it.
    assert (
        client.post("/api/v1/auth/mfa/setup", headers=auth(owner)).json()["secret"]
        == setup["secret"]
    )
    assert setup["otpauth_uri"].startswith("otpauth://totp/VeriDeploy:owner%40acme.test")
    assert "issuer=VeriDeploy" in setup["otpauth_uri"]
    with SessionLocal() as session:
        stored = session.scalar(select(User).where(User.email == "owner@acme.test"))
        assert stored.mfa_pending_secret.startswith("v1.")
        assert setup["secret"] not in stored.mfa_pending_secret and stored.mfa_secret is None

    wrong = client.post("/api/v1/auth/mfa/enable", headers=auth(owner), json={"code": "000000"})
    assert wrong.status_code == 400 and wrong.json()["detail"]["code"] == "invalid_mfa_code"
    secret = setup["secret"]
    used = next_code(secret)
    enabled = client.post(
        "/api/v1/auth/mfa/enable", headers=auth(owner), json={"code": used}
    ).json()
    assert len(enabled["recovery_codes"]) == 10
    assert claims_of(enabled["session"]["access_token"])["amr"] == ["pwd", "otp"]
    with SessionLocal() as session:
        stored = session.scalar(select(User).where(User.email == "owner@acme.test"))
        # Only digests of recovery codes are kept.
        assert enabled["recovery_codes"][0] not in json.dumps(stored.mfa_recovery_hashes)

    # A session from before enrollment no longer works; the new one does.
    stale = client.get("/api/v1/auth/me", headers=auth(owner))
    assert stale.status_code == 401 and stale.json()["detail"]["code"] == "mfa_session_required"
    assert client.get("/api/v1/auth/me", headers=auth(enabled["session"])).status_code == 200

    challenge = login(client).json()
    # The challenge proves only the password: the API refuses it as a session.
    assert (
        client.get(
            "/api/v1/auth/me", headers={"Authorization": f"Bearer {challenge['mfa_token']}"}
        ).status_code
        == 401
    )
    # The code used to enable cannot be replayed; the next one is accepted.
    replay = client.post(
        "/api/v1/auth/mfa/verify",
        json={"mfa_token": challenge["mfa_token"], "code": used},
    )
    assert replay.status_code == 401
    session = client.post(
        "/api/v1/auth/mfa/verify",
        json={"mfa_token": challenge["mfa_token"], "code": next_code(secret, 1)},
    )
    assert session.status_code == 200, session.text
    assert session.json()["recovery_codes_remaining"] == 10
    assert client.get("/api/v1/auth/me", headers=auth(session.json())).status_code == 200
    actions = [
        event["action"]
        for event in client.get(
            "/api/v1/audit-events?limit=50", headers=auth(session.json())
        ).json()
    ]
    assert {"auth.mfa_enabled", "auth.mfa_challenged", "auth.mfa_failed", "auth.login"} <= set(
        actions
    )


def test_recovery_codes_work_once(client, owner):
    _, codes, _ = enroll(client, owner)
    first = complete(client, "owner@acme.test", codes[0].upper().replace("-", " "))
    assert first.status_code == 200 and first.json()["recovery_codes_remaining"] == 9
    again = complete(client, "owner@acme.test", codes[0])
    assert again.status_code == 401


def test_five_wrong_codes_lock_the_second_step(client, owner):
    secret, _, _ = enroll(client, owner)
    for _ in range(5):
        assert complete(client, "owner@acme.test", "123456").status_code == 401
    locked = complete(client, "owner@acme.test", next_code(secret, 1))
    assert locked.status_code == 429 and locked.json()["detail"]["code"] == "mfa_locked"


def test_turning_it_off_needs_the_password_and_a_code(client, owner):
    secret, _, session = enroll(client, owner)
    wrong = client.post(
        "/api/v1/auth/mfa/disable",
        headers=auth(session),
        json={"password": "nope", "code": next_code(secret, 1)},
    )
    assert wrong.status_code == 400
    done = client.post(
        "/api/v1/auth/mfa/disable",
        headers=auth(session),
        json={"password": PASSWORD, "code": next_code(secret, 1)},
    )
    assert done.status_code == 204
    assert "access_token" in login(client).json()


def test_admins_reset_members_but_not_themselves(client, owner):
    member = add_member(client, owner)
    member_session = login(client, email="dev@acme.test").json()
    enroll(client, member_session)
    assert complete(client, "dev@acme.test", "000000").status_code == 401

    reset = client.post(f"/api/v1/users/{member['id']}/mfa/reset", headers=auth(owner))
    assert reset.status_code == 200 and reset.json()["mfa_enabled"] is False
    assert "access_token" in login(client, email="dev@acme.test").json()
    users = client.get("/api/v1/users", headers=auth(owner)).json()
    assert {user["email"]: user["mfa_enabled"] for user in users}["dev@acme.test"] is False

    me = next(user for user in users if user["email"] == "owner@acme.test")
    own = client.post(f"/api/v1/users/{me['id']}/mfa/reset", headers=auth(owner))
    assert own.status_code == 409 and own.json()["detail"]["code"] == "self_reset_not_allowed"


def test_an_organization_can_require_it(client, owner):
    add_member(client, owner)
    iso = client.get(
        "/api/v1/compliance/report", headers=auth(owner), params={"framework": "iso-27001"}
    ).json()
    mfa_now = next(check for check in iso["platform_checks"] if check["id"] == "mfa")
    assert mfa_now["status"] == "failing" and mfa_now["detail"].startswith("Only 0 of 2")
    # The admin must use it first, or they would lock themselves into enrollment.
    early = client.patch("/api/v1/tenant-controls", headers=auth(owner), json={"require_mfa": True})
    assert early.status_code == 409 and early.json()["detail"]["code"] == "mfa_required_first"
    _, _, admin = enroll(client, owner)
    required = client.patch(
        "/api/v1/tenant-controls", headers=auth(admin), json={"require_mfa": True}
    )
    assert required.status_code == 200 and required.json()["require_mfa"] is True

    def mfa_check(session):
        report = client.get(
            "/api/v1/compliance/report", headers=auth(session), params={"framework": "iso-27001"}
        ).json()
        return next(check for check in report["platform_checks"] if check["id"] == "mfa")

    assert mfa_check(admin)["status"] == "at_risk"

    member = login(client, email="dev@acme.test").json()
    assert member["mfa_enrollment_required"] is True
    blocked = client.get("/api/v1/releases", headers=auth(member))
    assert (
        blocked.status_code == 403 and blocked.json()["detail"]["code"] == "mfa_enrollment_required"
    )
    assert (
        client.get("/api/v1/auth/mfa", headers=auth(member)).json()["required_by_organization"]
        is True
    )
    secret, _, enrolled = enroll(client, member)
    assert client.get("/api/v1/releases", headers=auth(enrolled)).status_code == 200
    refused = client.post(
        "/api/v1/auth/mfa/disable",
        headers=auth(enrolled),
        json={"password": PASSWORD, "code": next_code(secret, 1)},
    )
    assert (
        refused.status_code == 409
        and refused.json()["detail"]["code"] == "mfa_required_by_organization"
    )
    assert mfa_check(admin)["status"] == "met"
    iso = client.get(
        "/api/v1/compliance/report", headers=auth(admin), params={"framework": "iso-27001"}
    ).json()
    assert next(c for c in iso["controls"] if c["id"] == "8.5")["status"] == "met"


def test_delegated_tokens_keep_the_second_step(client, owner):
    _, _, session = enroll(client, owner)
    issued = client.post("/api/v1/auth/mcp-token", headers=auth(session)).json()
    assert claims_of(issued["access_token"])["amr"] == ["pwd", "otp"]
    settings = get_settings()
    body = {
        "grant_type": "urn:ietf:params:oauth:grant-type:token-exchange",
        "subject_token_type": "urn:ietf:params:oauth:token-type:access_token",
        "client_id": settings.mcp_client_id,
        "client_secret": settings.mcp_client_secret,
    }
    exchanged = client.post(
        "/api/v1/auth/token-exchange", json={**body, "subject_token": issued["access_token"]}
    )
    assert exchanged.status_code == 200, exchanged.text
    token = exchanged.json()["access_token"]
    assert claims_of(token)["amr"] == ["pwd", "otp"]
    assert (
        client.get("/api/v1/releases", headers={"Authorization": f"Bearer {token}"}).status_code
        == 200
    )

    # An MCP token that never proved the second step cannot be exchanged for this member.
    forged, _ = sign_hs256_token(
        subject="owner@acme.test",
        tenant_id=session["tenant_id"],
        role="tenant_admin",
        secret=settings.oidc_hs256_secret,
        issuer=settings.oidc_issuer,
        audience=settings.mcp_audience,
        extra_claims={"scope": "releases:read", "amr": ["pwd"]},
    )
    refused = client.post("/api/v1/auth/token-exchange", json={**body, "subject_token": forged})
    assert refused.status_code == 401


def test_development_headers_and_service_identities_are_unaffected(client, headers):
    assert client.get("/api/v1/releases", headers=headers).status_code == 200
    status = client.get("/api/v1/auth/mfa", headers=headers)
    assert (
        status.status_code == 409 and status.json()["detail"]["code"] == "password_account_required"
    )

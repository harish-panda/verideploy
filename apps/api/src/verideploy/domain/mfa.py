"""Two-step sign-in with time-based codes and recovery codes (ADR 0033).

Enrollment: a signed-in member asks for a new secret, adds it to an authenticator app (by QR
code or by typing the key) and confirms one code. Only then is it switched on; they receive ten
single-use recovery codes, shown once, and a new session that records the second step.

Sign-in: when a member uses two-step sign-in, the password alone returns a short-lived
challenge token instead of a session. The challenge plus a current code, or a recovery code,
returns the session. Five wrong codes in a row lock the second step for fifteen minutes, and a
code is never accepted twice.

Every session records how it was authenticated in its ``amr`` claim, and the identity layer
checks it on each request (api/dependencies.py).
"""

from datetime import timedelta

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from verideploy.api.dependencies import RequestIdentity, assert_identity_active
from verideploy.config import get_settings
from verideploy.database import bind_tenant
from verideploy.domain import service
from verideploy.domain.enums import TenantStatus
from verideploy.domain.models import Tenant, User, now
from verideploy.domain.monitoring import as_utc
from verideploy.security import secret_box, totp
from verideploy.security.passwords import verify_password
from verideploy.security.tokens import InvalidToken, sign_hs256_token, verify_hs256_token

MAX_FAILURES = 5
LOCKOUT = timedelta(minutes=15)
PASSWORD_ONLY = ("pwd",)
TWO_STEP = ("pwd", "otp")


def _error(code: int, error: str, message: str) -> HTTPException:
    return HTTPException(code, {"code": error, "message": message})


def _context(user: User) -> str:
    # Binds a sealed secret to its owner: copied into another row, it will not open.
    return f"{user.tenant_id}:{user.id}"


def _seal(user: User, secret: str) -> str:
    return secret_box.seal(secret, key=get_settings().mfa_encryption_key, context=_context(user))


def _open(user: User, sealed: str) -> str:
    return secret_box.open_sealed(
        sealed, key=get_settings().mfa_encryption_key, context=_context(user)
    )


def _member(session: Session, identity: RequestIdentity) -> User:
    bind_tenant(session, identity.tenant_id)
    user = session.scalar(
        select(User).where(User.tenant_id == identity.tenant_id, User.email == identity.actor_id)
    )
    if user is None:
        raise _error(
            status.HTTP_409_CONFLICT,
            "password_account_required",
            "Two-step sign-in is for members who sign in with a password.",
        )
    return user


def status_of(session: Session, identity: RequestIdentity) -> dict:
    user = _member(session, identity)
    controls = service.get_tenant_controls(session, identity)
    return {
        "enabled": user.mfa_enabled_at is not None,
        "enabled_at": user.mfa_enabled_at,
        "recovery_codes_remaining": len(user.mfa_recovery_hashes or []),
        "required_by_organization": controls.require_mfa,
    }


def start_setup(session: Session, identity: RequestIdentity) -> dict:
    user = _member(session, identity)
    if user.mfa_enabled_at is not None:
        raise _error(
            status.HTTP_409_CONFLICT,
            "mfa_already_enabled",
            "Two-step sign-in is already on. Turn it off first to use a new device.",
        )
    # A setup already in progress keeps its secret, so a second tab or a repeated request shows
    # the same QR code instead of replacing the one the member may already have scanned.
    secret = None
    if user.mfa_pending_secret:
        try:
            secret = _open(user, user.mfa_pending_secret)
        except secret_box.SecretBoxError:
            secret = None
    if secret is None:
        secret = totp.new_secret()
        user.mfa_pending_secret = _seal(user, secret)
        service.audit(session, identity, "auth.mfa_setup_started", user)
        session.commit()
    tenant = service.assert_tenant(session, identity)
    settings = get_settings()
    account = f"{user.email} ({tenant.slug})"
    return {
        "secret": secret,
        "otpauth_uri": totp.provisioning_uri(
            secret, account=account, issuer=settings.mfa_issuer_name
        ),
        "issuer": settings.mfa_issuer_name,
        "account": account,
    }


def enable(session: Session, identity: RequestIdentity, code: str) -> dict:
    user = _member(session, identity)
    if user.mfa_enabled_at is not None:
        raise _error(
            status.HTTP_409_CONFLICT, "mfa_already_enabled", "Two-step sign-in is already on."
        )
    if not user.mfa_pending_secret:
        raise _error(status.HTTP_409_CONFLICT, "mfa_setup_required", "Start the setup first.")
    secret = _open(user, user.mfa_pending_secret)
    step = totp.match(secret, code, last_step=None)
    if step is None:
        service.audit(session, identity, "auth.mfa_setup_failed", user, outcome="failure")
        session.commit()
        raise _error(
            status.HTTP_400_BAD_REQUEST,
            "invalid_mfa_code",
            "That code does not match. Check the time on your phone and try the newest code.",
        )
    codes = totp.new_recovery_codes()
    user.mfa_secret = user.mfa_pending_secret
    user.mfa_pending_secret = None
    user.mfa_enabled_at = now()
    user.mfa_last_step = step
    user.mfa_recovery_hashes = [totp.hash_recovery_code(item) for item in codes]
    user.mfa_failed_attempts = 0
    user.mfa_locked_until = None
    service.audit(session, identity, "auth.mfa_enabled", user)
    session.commit()
    tenant = session.get(Tenant, user.tenant_id)
    # The member just proved the second step, so the new session says so.
    return {"recovery_codes": codes, "session": service.issue_session(tenant, user, amr=TWO_STEP)}


def disable(session: Session, identity: RequestIdentity, password: str, code: str) -> None:
    user = _member(session, identity)
    if user.mfa_enabled_at is None:
        raise _error(status.HTTP_409_CONFLICT, "mfa_not_enabled", "Two-step sign-in is not on.")
    if service.get_tenant_controls(session, identity).require_mfa:
        raise _error(
            status.HTTP_409_CONFLICT,
            "mfa_required_by_organization",
            "Your organization requires two-step sign-in, so it cannot be turned off.",
        )
    if not verify_password(password, user.password_hash) or not _spend_code(user, code):
        service.audit(session, identity, "auth.mfa_disable_failed", user, outcome="failure")
        session.commit()
        raise _error(
            status.HTTP_400_BAD_REQUEST, "invalid_credentials", "The password or code is wrong."
        )
    _clear(user)
    service.audit(session, identity, "auth.mfa_disabled", user)
    session.commit()


def reset_for_member(session: Session, identity: RequestIdentity, user_id: str) -> User:
    """An admin clears a member's second step, for a lost phone and no recovery codes left."""
    bind_tenant(session, identity.tenant_id)
    user = session.scalar(
        select(User).where(User.tenant_id == identity.tenant_id, User.id == user_id)
    )
    if user is None:
        raise _error(status.HTTP_404_NOT_FOUND, "user_not_found", "Member not found.")
    if user.email == identity.actor_id:
        # Otherwise an admin could skip the code that turning it off requires.
        raise _error(
            status.HTTP_409_CONFLICT,
            "self_reset_not_allowed",
            "Use Turn off in your own settings; another admin can reset yours.",
        )
    _clear(user)
    service.audit(session, identity, "user.mfa_reset", user, {"email": user.email})
    session.commit()
    session.refresh(user)
    return user


def _clear(user: User) -> None:
    user.mfa_secret = None
    user.mfa_pending_secret = None
    user.mfa_enabled_at = None
    user.mfa_recovery_hashes = []
    user.mfa_last_step = None
    user.mfa_failed_attempts = 0
    user.mfa_locked_until = None


def _spend_code(user: User, code: str) -> str | None:
    """Accept a current time-based code or an unused recovery code; return which kind it was."""
    secret = _open(user, user.mfa_secret)
    step = totp.match(secret, code, last_step=user.mfa_last_step)
    if step is not None:
        user.mfa_last_step = step
        return "totp"
    remaining = totp.use_recovery_code(code, list(user.mfa_recovery_hashes or []))
    if remaining is not None:
        user.mfa_recovery_hashes = remaining
        return "recovery_code"
    return None


# ---------- Sign-in ----------


def challenge(tenant: Tenant, user: User) -> dict:
    """The answer to a correct password when the member uses two-step sign-in."""
    settings = get_settings()
    token, expires_at = sign_hs256_token(
        subject=user.email,
        tenant_id=tenant.id,
        role=user.role,
        secret=settings.oidc_hs256_secret,
        issuer=settings.oidc_issuer,
        audience=settings.mfa_challenge_audience,
        expires_in=settings.mfa_challenge_ttl_seconds,
        extra_claims={"amr": list(PASSWORD_ONLY)},
    )
    return {"mfa_required": True, "mfa_token": token, "expires_at": expires_at}


def complete_sign_in(session: Session, mfa_token: str, code: str) -> dict:
    settings = get_settings()
    try:
        claims = verify_hs256_token(
            mfa_token,
            secret=settings.oidc_hs256_secret,
            issuer=settings.oidc_issuer,
            audience=settings.mfa_challenge_audience,
        )
    except InvalidToken as error:
        raise _error(
            status.HTTP_401_UNAUTHORIZED,
            "mfa_challenge_expired",
            "Sign in again to get a new code prompt.",
        ) from error
    tenant = session.get(Tenant, claims.tenant_id)
    identity = RequestIdentity(
        tenant_id=claims.tenant_id, actor_id=claims.subject, role=claims.role
    )
    bind_tenant(session, identity.tenant_id)
    user = session.scalar(
        select(User).where(User.tenant_id == identity.tenant_id, User.email == identity.actor_id)
    )
    if tenant is None or user is None or user.mfa_enabled_at is None:
        raise _error(
            status.HTTP_401_UNAUTHORIZED,
            "mfa_challenge_expired",
            "Sign in again to get a new code prompt.",
        )
    if tenant.status == TenantStatus.SUSPENDED.value or not user.is_active:
        assert_identity_active(session, identity)
    if user.mfa_locked_until and as_utc(user.mfa_locked_until) > now():
        raise _error(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "mfa_locked",
            "Too many wrong codes. Wait 15 minutes, or ask an admin to reset your "
            "two-step sign-in.",
        )
    method = _spend_code(user, code)
    if method is None:
        user.mfa_failed_attempts = (user.mfa_failed_attempts or 0) + 1
        locked = user.mfa_failed_attempts >= MAX_FAILURES
        if locked:
            user.mfa_locked_until = now() + LOCKOUT
            user.mfa_failed_attempts = 0
        service.audit(
            session, identity, "auth.mfa_failed", user, {"locked": locked}, outcome="failure"
        )
        session.commit()
        raise _error(status.HTTP_401_UNAUTHORIZED, "invalid_mfa_code", "That code is not valid.")
    user.mfa_failed_attempts = 0
    user.mfa_locked_until = None
    user.last_login_at = now()
    remaining = len(user.mfa_recovery_hashes or [])
    service.audit(session, identity, "auth.login", user, {"role": user.role, "second_step": method})
    session.commit()
    return {
        **service.issue_session(tenant, user, amr=TWO_STEP),
        "recovery_codes_remaining": remaining,
    }

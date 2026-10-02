from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Header, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from verideploy.config import get_settings
from verideploy.database import bind_tenant, get_session
from verideploy.domain.enums import Role, TenantStatus
from verideploy.domain.models import Tenant, TenantControls, User
from verideploy.security.tokens import InvalidToken, verify_hs256_token


@dataclass(frozen=True)
class RequestIdentity:
    tenant_id: str
    actor_id: str
    role: str
    # How the session was authenticated (RFC 8176): ("pwd",) or ("pwd", "otp"). Empty for the
    # development headers and service identities, which two-step sign-in does not apply to.
    amr: tuple[str, ...] = ()


# A member who must enroll in two-step sign-in can reach only these until they do (ADR 0033).
MFA_ENROLLMENT_PATHS = frozenset(
    {"/api/v1/auth/me", "/api/v1/auth/mfa", "/api/v1/auth/mfa/setup", "/api/v1/auth/mfa/enable"}
)


def request_identity(
    request: Request,
    session: Annotated[Session, Depends(get_session)],
    authorization: Annotated[str | None, Header(alias="Authorization")] = None,
    tenant_id: Annotated[str | None, Header(alias="X-Tenant-ID")] = None,
    actor_id: Annotated[str | None, Header(alias="X-Actor-ID")] = None,
    role: Annotated[str, Header(alias="X-Role")] = "developer",
) -> RequestIdentity:
    settings = get_settings()
    if authorization:
        scheme, _, token = authorization.partition(" ")
        if scheme.lower() != "bearer" or not token:
            raise authentication_error()
        try:
            claims = verify_hs256_token(
                token,
                secret=settings.oidc_hs256_secret,
                issuer=settings.oidc_issuer,
                audience=settings.oidc_audience,
            )
            Role(claims.role)
        except (InvalidToken, ValueError) as error:
            raise authentication_error() from error
        identity = RequestIdentity(
            tenant_id=claims.tenant_id,
            actor_id=claims.subject,
            role=claims.role,
            amr=tuple(claims.claims.get("amr") or ("pwd",)),
        )
        assert_identity_active(session, identity, path=request.url.path, bearer=True)
        return identity
    else:
        if settings.environment != "development":
            raise authentication_error()
        if not tenant_id or not actor_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="X-Tenant-ID and X-Actor-ID are required in Phase 1 development mode",
            )
        identity = RequestIdentity(tenant_id=tenant_id, actor_id=actor_id, role=role)
    assert_identity_active(session, identity)
    return identity


def assert_identity_active(
    session: Session, identity: RequestIdentity, *, path: str | None = None, bearer: bool = False
) -> None:
    """Reject a suspended organization or a deactivated member on every request.

    Tokens are stateless and live for an hour, so checking the stored state here is what makes
    suspension and deactivation take effect immediately (ADR 0025). Identities without a user
    row, such as CI service accounts, are governed by the organization check alone.

    For bearer sessions it also enforces two-step sign-in (ADR 0033): a member who uses it must
    present a session that proved it, and when the organization requires it, a member who has not
    enrolled may reach only the enrollment endpoints.
    """
    tenant = session.get(Tenant, identity.tenant_id)
    if tenant is not None and tenant.status == TenantStatus.SUSPENDED.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "organization_suspended",
                "message": "This organization is suspended. Contact your platform administrator.",
            },
        )
    bind_tenant(session, identity.tenant_id)
    user = session.execute(
        select(User.is_active, User.mfa_enabled_at).where(
            User.tenant_id == identity.tenant_id, User.email == identity.actor_id
        )
    ).first()
    if user is None:
        return
    if user.is_active is False:
        raise authentication_error()
    if not bearer:
        return
    if user.mfa_enabled_at is not None:
        if "otp" not in identity.amr:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={
                    "code": "mfa_session_required",
                    "message": "Sign in again with your two-step code.",
                },
                headers={"WWW-Authenticate": "Bearer"},
            )
        return
    required = session.scalar(
        select(TenantControls.require_mfa).where(TenantControls.tenant_id == identity.tenant_id)
    )
    if required and path not in MFA_ENROLLMENT_PATHS:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "mfa_enrollment_required",
                "message": "Your organization requires two-step sign-in. Set it up to continue.",
            },
        )


def authentication_error() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="A valid bearer identity is required",
        headers={"WWW-Authenticate": "Bearer"},
    )


def require_roles(*allowed_roles: Role):
    allowed = frozenset(allowed_roles)

    def authorize(
        identity: Annotated[RequestIdentity, Depends(request_identity)],
    ) -> RequestIdentity:
        try:
            role = Role(identity.role)
        except ValueError as error:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Role is not recognized") from error
        if role not in allowed:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Role cannot perform this operation")
        return identity

    return authorize

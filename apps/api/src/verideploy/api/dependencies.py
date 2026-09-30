from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from verideploy.config import get_settings
from verideploy.database import bind_tenant, get_session
from verideploy.domain.enums import Role, TenantStatus
from verideploy.domain.models import Tenant, User
from verideploy.security.tokens import InvalidToken, verify_hs256_token


@dataclass(frozen=True)
class RequestIdentity:
    tenant_id: str
    actor_id: str
    role: str


def request_identity(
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
        )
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


def assert_identity_active(session: Session, identity: RequestIdentity) -> None:
    """Reject a suspended organization or a deactivated member on every request.

    Tokens are stateless and live for an hour, so checking the stored state here is what makes
    suspension and deactivation take effect immediately (ADR 0025). Identities without a user
    row, such as CI service accounts, are governed by the organization check alone.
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
    user_active = session.scalar(
        select(User.is_active).where(
            User.tenant_id == identity.tenant_id, User.email == identity.actor_id
        )
    )
    if user_active is False:
        raise authentication_error()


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

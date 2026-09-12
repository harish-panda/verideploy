from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Header, HTTPException, status
from verideploy.config import get_settings
from verideploy.domain.enums import Role
from verideploy.security.tokens import InvalidToken, verify_hs256_token


@dataclass(frozen=True)
class RequestIdentity:
    tenant_id: str
    actor_id: str
    role: str


def request_identity(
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
        return RequestIdentity(
            tenant_id=claims.tenant_id,
            actor_id=claims.subject,
            role=claims.role,
        )

    if settings.environment != "development":
        raise authentication_error()
    if not tenant_id or not actor_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="X-Tenant-ID and X-Actor-ID are required in Phase 1 development mode",
        )
    return RequestIdentity(tenant_id=tenant_id, actor_id=actor_id, role=role)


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

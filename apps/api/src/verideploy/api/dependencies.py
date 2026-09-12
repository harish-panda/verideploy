from dataclasses import dataclass
from typing import Annotated

from fastapi import Header, HTTPException, status


@dataclass(frozen=True)
class RequestIdentity:
    tenant_id: str
    actor_id: str
    role: str


def request_identity(
    tenant_id: Annotated[str | None, Header(alias="X-Tenant-ID")] = None,
    actor_id: Annotated[str | None, Header(alias="X-Actor-ID")] = None,
    role: Annotated[str, Header(alias="X-Role")] = "developer",
) -> RequestIdentity:
    if not tenant_id or not actor_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="X-Tenant-ID and X-Actor-ID are required in Phase 1 development mode",
        )
    return RequestIdentity(tenant_id=tenant_id, actor_id=actor_id, role=role)

"""Tokens for the MCP server and the exchange it uses to read on a user's behalf (ADR 0030).

1. A signed-in user asks for an MCP token: it carries the MCP audience and read scopes, so
   the MCP server accepts it and the API does not.
2. The agent sends that token to the MCP server, which verifies it.
3. To read live data, the MCP server exchanges it here, authenticating with its own client
   credentials, for a short-lived API token (RFC 8693 token exchange). The new token has the
   viewer role whatever the user's role, so a delegated call can never change anything, and its
   `act` claim names the MCP server as the actor. The user's token itself never reaches the API:
   that is the token passthrough the MCP specification forbids.
"""

import hmac
import time

from fastapi import HTTPException
from sqlalchemy.orm import Session
from verideploy.api.dependencies import RequestIdentity, assert_identity_active
from verideploy.config import get_settings
from verideploy.domain import service
from verideploy.security.tokens import InvalidToken, sign_hs256_token, verify_hs256_token

READ_SCOPES = ("releases:read", "monitoring:read", "compliance:read")
TOKEN_EXCHANGE = "urn:ietf:params:oauth:grant-type:token-exchange"
ACCESS_TOKEN_TYPE = "urn:ietf:params:oauth:token-type:access_token"


def issue_mcp_token(session: Session, identity: RequestIdentity) -> dict:
    settings = get_settings()
    tenant = service.assert_tenant(session, identity)
    scope = " ".join(READ_SCOPES)
    token, expires_at = sign_hs256_token(
        subject=identity.actor_id,
        tenant_id=identity.tenant_id,
        role=identity.role,
        secret=settings.oidc_hs256_secret,
        issuer=settings.oidc_issuer,
        audience=settings.mcp_audience,
        expires_in=settings.mcp_token_ttl_seconds,
        # How the user signed in travels with the delegation, so two-step sign-in still applies.
        extra_claims={"scope": scope, "azp": "verideploy-portal", "amr": list(identity.amr)},
    )
    service.audit(session, identity, "auth.mcp_token_issued", tenant, {"scope": scope})
    session.commit()
    return {
        "access_token": token,
        "token_type": "Bearer",
        "expires_at": expires_at,
        "audience": settings.mcp_audience,
        "scope": scope,
    }


def _oauth_error(code: int, error: str, description: str) -> HTTPException:
    return HTTPException(code, {"error": error, "error_description": description})


def exchange_token(
    session: Session,
    *,
    subject_token: str,
    client_id: str,
    client_secret: str,
    requested_scope: str | None,
) -> dict:
    settings = get_settings()
    known_client = hmac.compare_digest(client_id, settings.mcp_client_id) and hmac.compare_digest(
        client_secret, settings.mcp_client_secret
    )
    if not known_client:
        raise _oauth_error(401, "invalid_client", "Client authentication failed.")
    try:
        claims = verify_hs256_token(
            subject_token,
            secret=settings.oidc_hs256_secret,
            issuer=settings.oidc_issuer,
            audience=settings.mcp_audience,
        )
    except InvalidToken as error:
        # An API session token presented here fails too: only MCP-audience tokens exchange.
        raise _oauth_error(
            400, "invalid_grant", "The subject token is not a valid MCP token."
        ) from error
    granted = set(claims.scope.split())
    if requested_scope:
        requested = set(requested_scope.split())
        if not requested <= granted:
            raise _oauth_error(
                400, "invalid_scope", "The requested scope exceeds the subject token."
            )
        granted = requested
    amr = tuple(claims.claims.get("amr") or ("pwd",))
    identity = RequestIdentity(
        tenant_id=claims.tenant_id, actor_id=claims.subject, role="viewer", amr=amr
    )
    # A suspended organization, a deactivated user or a missing second step loses delegated
    # access at once too.
    assert_identity_active(session, identity, bearer=True)
    subject_expiry = int(claims.claims.get("exp", 0))
    lifetime = max(1, min(settings.mcp_token_ttl_seconds, subject_expiry - int(time.time())))
    scope = " ".join(sorted(granted))
    token, _ = sign_hs256_token(
        subject=claims.subject,
        tenant_id=claims.tenant_id,
        role="viewer",
        secret=settings.oidc_hs256_secret,
        issuer=settings.oidc_issuer,
        audience=settings.oidc_audience,
        expires_in=lifetime,
        extra_claims={
            "scope": scope,
            "azp": client_id,
            "act": {"sub": client_id},
            "amr": list(amr),
        },
    )
    tenant = service.assert_tenant(session, identity)
    service.audit(
        session, identity, "auth.token_exchanged", tenant, {"client_id": client_id, "scope": scope}
    )
    session.commit()
    return {
        "access_token": token,
        "issued_token_type": ACCESS_TOKEN_TYPE,
        "token_type": "Bearer",
        "expires_in": lifetime,
        "scope": scope,
    }

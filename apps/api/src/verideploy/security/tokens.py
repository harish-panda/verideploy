import base64
import hashlib
import hmac
import json
import time
from dataclasses import dataclass, field
from typing import Any


class InvalidToken(ValueError):
    pass


@dataclass(frozen=True)
class IdentityClaims:
    subject: str
    tenant_id: str
    role: str
    # Space-separated OAuth scopes; empty for ordinary API session tokens.
    scope: str = ""
    # Every verified claim, for callers that need more than identity (for example `act`).
    claims: dict[str, Any] = field(default_factory=dict, compare=False)


def encode_segment(value: dict[str, Any]) -> str:
    encoded = json.dumps(value, separators=(",", ":"), sort_keys=True).encode()
    return base64.urlsafe_b64encode(encoded).rstrip(b"=").decode()


def sign_hs256_token(
    *,
    subject: str,
    tenant_id: str,
    role: str,
    secret: str,
    issuer: str,
    audience: str,
    expires_in: int = 3600,
    now: int | None = None,
    extra_claims: dict[str, Any] | None = None,
) -> tuple[str, int]:
    """Mint a token for the local adapter, returning the token and its expiry."""
    issued_at = int(time.time()) if now is None else now
    expires_at = issued_at + expires_in
    header = encode_segment({"alg": "HS256", "typ": "JWT"})
    payload = encode_segment(
        {
            **(extra_claims or {}),
            "iss": issuer,
            "aud": audience,
            "sub": subject,
            "tenant_id": tenant_id,
            "role": role,
            "iat": issued_at,
            "exp": expires_at,
        }
    )
    signing_input = f"{header}.{payload}"
    signature = hmac.new(secret.encode(), signing_input.encode(), hashlib.sha256).digest()
    encoded_signature = base64.urlsafe_b64encode(signature).rstrip(b"=").decode()
    return f"{signing_input}.{encoded_signature}", expires_at


def decode_segment(segment: str) -> dict[str, Any]:
    try:
        padding = "=" * (-len(segment) % 4)
        decoded = base64.urlsafe_b64decode(segment + padding)
        value = json.loads(decoded)
    except (ValueError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise InvalidToken("Token encoding is invalid") from error
    if not isinstance(value, dict):
        raise InvalidToken("Token segment must be an object")
    return value


def verify_hs256_token(
    token: str,
    *,
    secret: str,
    issuer: str,
    audience: str,
    now: int | None = None,
) -> IdentityClaims:
    """Validate the Phase 1 local JWT adapter using OIDC-compatible claims."""
    try:
        encoded_header, encoded_payload, encoded_signature = token.split(".")
    except ValueError as error:
        raise InvalidToken("Token must contain three segments") from error

    header = decode_segment(encoded_header)
    payload = decode_segment(encoded_payload)
    if header.get("alg") != "HS256":
        raise InvalidToken("Only HS256 is enabled by the local Phase 1 adapter")

    signing_input = f"{encoded_header}.{encoded_payload}".encode()
    expected = hmac.new(secret.encode(), signing_input, hashlib.sha256).digest()
    try:
        supplied = base64.urlsafe_b64decode(encoded_signature + "=" * (-len(encoded_signature) % 4))
    except (ValueError, base64.binascii.Error) as error:
        raise InvalidToken("Token signature encoding is invalid") from error
    if not hmac.compare_digest(expected, supplied):
        raise InvalidToken("Token signature is invalid")

    current_time = int(time.time()) if now is None else now
    if payload.get("iss") != issuer or payload.get("aud") != audience:
        raise InvalidToken("Token issuer or audience is invalid")
    if not isinstance(payload.get("exp"), int) or payload["exp"] <= current_time:
        raise InvalidToken("Token is expired")
    subject = payload.get("sub")
    tenant_id = payload.get("tenant_id")
    role = payload.get("role")
    if not all(isinstance(value, str) and value for value in (subject, tenant_id, role)):
        raise InvalidToken("Token identity claims are incomplete")
    scope = payload.get("scope", "")
    if not isinstance(scope, str):
        raise InvalidToken("Token scope must be a string")
    return IdentityClaims(
        subject=subject, tenant_id=tenant_id, role=role, scope=scope, claims=payload
    )

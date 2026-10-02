"""Encrypt small secrets at rest with AES-256-GCM (ADR 0033).

TOTP secrets must be readable to check a code, so they cannot be hashed like passwords. Each
value is sealed with a random nonce and bound to its owner through the associated data, so a
sealed secret copied into another member's row fails to open. The "v1." prefix leaves room to
rotate the key or algorithm later.
"""

import base64
import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

PREFIX = "v1."


class SecretBoxError(ValueError):
    pass


def _cipher(key: str) -> AESGCM:
    try:
        raw = base64.urlsafe_b64decode(key)
    except ValueError as error:
        raise SecretBoxError("The MFA encryption key is not valid base64") from error
    if len(raw) != 32:
        raise SecretBoxError("The MFA encryption key must be 32 bytes")
    return AESGCM(raw)


def seal(plaintext: str, *, key: str, context: str) -> str:
    nonce = os.urandom(12)
    sealed = _cipher(key).encrypt(nonce, plaintext.encode(), context.encode())
    return PREFIX + base64.urlsafe_b64encode(nonce + sealed).decode()


def open_sealed(value: str, *, key: str, context: str) -> str:
    if not value.startswith(PREFIX):
        raise SecretBoxError("Unknown sealed value format")
    try:
        blob = base64.urlsafe_b64decode(value[len(PREFIX) :])
        return _cipher(key).decrypt(blob[:12], blob[12:], context.encode()).decode()
    except (ValueError, InvalidTag) as error:
        raise SecretBoxError("The sealed value could not be opened") from error

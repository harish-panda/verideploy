import base64
import hashlib
import hmac
import secrets

# scrypt cost parameters (RFC 7914). n=2**14, r=8 costs about 16 MiB and tens of
# milliseconds per hash: slow enough to resist offline guessing, fast enough for a demo.
SCRYPT_N = 2**14
SCRYPT_R = 8
SCRYPT_P = 1
SALT_BYTES = 16
KEY_BYTES = 32


def _b64(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode()


def _unb64(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def _derive(password: str, salt: bytes, n: int, r: int, p: int) -> bytes:
    return hashlib.scrypt(
        password.encode(), salt=salt, n=n, r=r, p=p, maxmem=128 * n * r * 2, dklen=KEY_BYTES
    )


def hash_password(password: str) -> str:
    """Return a self-describing scrypt hash; the parameters travel with it for future tuning."""
    salt = secrets.token_bytes(SALT_BYTES)
    key = _derive(password, salt, SCRYPT_N, SCRYPT_R, SCRYPT_P)
    return f"scrypt${SCRYPT_N}${SCRYPT_R}${SCRYPT_P}${_b64(salt)}${_b64(key)}"


def verify_password(password: str, encoded: str) -> bool:
    try:
        scheme, n, r, p, salt, expected = encoded.split("$")
        if scheme != "scrypt":
            return False
        key = _derive(password, _unb64(salt), int(n), int(r), int(p))
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(key, _unb64(expected))


# Hashed once so a login for an unknown email still pays the full scrypt cost; otherwise
# the response time would reveal which emails have accounts.
DUMMY_HASH = hash_password(secrets.token_urlsafe(16))

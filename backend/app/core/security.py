"""密码散列与令牌生成。"""

import base64
import hashlib
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except VerifyMismatchError:
        return False
    except Exception:
        # 散列格式损坏等异常一律视为验证失败，不向前端泄露细节。
        return False


def generate_token() -> str:
    return secrets.token_urlsafe(32)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def sha256_hex(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def sign_payload(payload: str, secret: str) -> str:
    digest = hmac_sha256(secret, payload)
    return base64.urlsafe_b64encode(
        digest.digest()
    ).decode("ascii").rstrip("=")


def hmac_sha256(secret: str, payload: str):
    import hmac

    return hmac.new(secret.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256)

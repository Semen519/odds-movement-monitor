import os
from datetime import UTC, datetime, timedelta

import jwt
from fastapi import HTTPException
from pwdlib import PasswordHash

JWT_ALGORITHM = "HS256"
password_hash = PasswordHash.recommended()


def secret_key() -> str:
    secret = os.getenv("JWT_SECRET_KEY", "")
    if len(secret.encode()) < 32:
        raise HTTPException(503, "Авторизация не настроена")
    return secret


def create_token(user_id: int) -> str:
    try:
        minutes = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30"))
    except ValueError as exc:
        raise HTTPException(503, "Авторизация не настроена") from exc
    if minutes <= 0:
        raise HTTPException(503, "Авторизация не настроена")
    return jwt.encode(
        {"sub": str(user_id), "exp": datetime.now(UTC) + timedelta(minutes=minutes)},
        secret_key(),
        algorithm=JWT_ALGORITHM,
    )


def verify_token(token: str) -> int | None:
    """Проверяет подпись и срок действия JWT. В sub ожидается строка с users.id."""
    secret = secret_key()
    try:
        claims = jwt.decode(
            token,
            secret,
            algorithms=[JWT_ALGORITHM],
            options={"require": ["sub", "exp"]},
        )
        user_id = int(claims["sub"])
    except (jwt.InvalidTokenError, TypeError, ValueError, OverflowError):
        return None

    if not 0 < user_id <= 2_147_483_647 or str(user_id) != claims["sub"]:
        return None
    return user_id

"""Контракт с модулем авторизации: sub содержит строковое представление users.id."""

import os
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.db.models import User
from app.db.session import SessionDep

bearer = HTTPBearer(
    auto_error=False,
    bearerFormat="JWT",
    description="Вставьте JWT без префикса Bearer.",
)


def unauthorized() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Требуется действующий JWT",
        headers={"WWW-Authenticate": "Bearer"},
    )


def require_user_id(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> int:
    if credentials is None:
        raise unauthorized()

    secret = os.getenv("JWT_SECRET_KEY", "")
    if len(secret.encode()) < 32:
        raise HTTPException(status_code=503, detail="Проверка JWT не настроена")
    try:
        claims = jwt.decode(
            credentials.credentials,
            secret,
            algorithms=["HS256"],
            options={"require": ["sub", "exp"]},
        )
        user_id = int(claims["sub"])
    except (jwt.InvalidTokenError, TypeError, ValueError, OverflowError) as exc:
        raise unauthorized() from exc

    if not 0 < user_id <= 2_147_483_647 or str(user_id) != claims["sub"]:
        raise unauthorized()
    return user_id


def get_current_user(
    user_id: Annotated[int, Depends(require_user_id)], session: SessionDep
) -> User:
    user = session.get(User, user_id)
    if user is None:
        raise unauthorized()
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.security import verify_token
from app.db.models import User
from app.db.session import SessionDep
from app.schemas.auth import Credentials, PublicUser, Token
from app.schemas.history import ErrorResponse
from app.services import auth

router = APIRouter(prefix="/auth", tags=["Авторизация"])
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
    user_id = verify_token(credentials.credentials)
    if user_id is None:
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


@router.post(
    "/register", status_code=201, summary="Регистрация пользователя",
    responses={
        409: {"model": ErrorResponse, "description": "Имя пользователя занято"},
        503: {"model": ErrorResponse, "description": "База данных недоступна"},
    },
)
def register(data: Credentials, session: SessionDep) -> PublicUser:
    return auth.register(session, data)


@router.post(
    "/login", summary="Получить JWT для кнопки Authorize",
    responses={
        401: {"model": ErrorResponse, "description": "Неверные учётные данные"},
        503: {"model": ErrorResponse, "description": "БД или авторизация не настроены"},
    },
)
def login(data: Credentials, session: SessionDep) -> Token:
    return auth.login(session, data)

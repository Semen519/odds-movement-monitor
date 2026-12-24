from fastapi import APIRouter

from app.db.session import SessionDep
from app.schemas.auth import Credentials, PublicUser, Token
from app.schemas.history import ErrorResponse
from app.services import auth

router = APIRouter(prefix="/auth", tags=["Авторизация"])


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

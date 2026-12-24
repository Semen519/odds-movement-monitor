from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import create_token, password_hash
from app.db.models import User
from app.schemas.auth import Credentials, PublicUser, Token


def register(session: Session, data: Credentials) -> PublicUser:
    user = User(username=data.username, password_hash=password_hash.hash(data.password))
    session.add(user)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise HTTPException(409, "Имя пользователя занято") from exc
    session.refresh(user)
    return PublicUser(id=user.id, username=user.username)


def login(session: Session, data: Credentials) -> Token:
    user = session.scalar(select(User).where(User.username == data.username))
    if user is None or not password_hash.verify(data.password, user.password_hash):
        raise HTTPException(401, "Неверное имя пользователя или пароль",
                            headers={"WWW-Authenticate": "Bearer"})
    return Token(access_token=create_token(user.id))

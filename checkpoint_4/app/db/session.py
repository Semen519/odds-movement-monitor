import os
from collections.abc import Iterator
from functools import cache
from pathlib import Path
from typing import Annotated

from dotenv import load_dotenv
from fastapi import Depends
from sqlalchemy import Engine, create_engine
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import ArgumentError
from sqlalchemy.orm import Session

load_dotenv(Path(__file__).resolve().parents[2] / ".env") #позволяет найти нужный .env независимо от того, из какой директории запустили приложение.


def database_url() -> URL:
    value = os.getenv("DATABASE_URL")
    if not value:
        raise ArgumentError("Укажите DATABASE_URL в окружении или в checkpoint_4/.env")
    url = make_url(value)
    if url.drivername == "postgresql":
        return url.set(drivername="postgresql+psycopg")
    return url


@cache #кешируем именно Engine. Результаты прогнозов и запросов к базе здесь не кешируются
def get_engine() -> Engine: #Engine управляет взаимодействием приложения с бд, в частности, управляет пулом соединений 
    return create_engine(database_url(), pool_pre_ping=True)



def get_session() -> Iterator[Session]: #Ф
    with Session(get_engine()) as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]

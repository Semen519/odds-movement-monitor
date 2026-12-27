import logging

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import text

from app.db.session import get_engine
from app.ml.model import load_model

router = APIRouter(tags=["Сервис"])


class Info(BaseModel):
    name: str = "Odds Movement Monitor"
    description: str = "Вероятность аномального движения линии в следующие 10 минут"
    model: str = "LogisticRegression"
    horizon_minutes: int = 10
    outcomes: tuple[str, ...] = ("home", "draw", "away", "over_2.5")


class Health(BaseModel):
    ready: bool
    database: bool
    model: bool


@router.get("/info")
def info() -> Info:
    return Info()


@router.get("/health", response_model=Health, responses={503: {"model": Health}})
def health() -> JSONResponse:
    database = model = False
    try:
        with get_engine().connect() as connection:
            connection.execute(text("SELECT 1"))
        database = True
    except Exception as exc:  # noqa: BLE001 -- readiness must report dependency failures
        logging.getLogger(__name__).warning("Health dependency failed: %s", type(exc).__name__)
    try:
        load_model()
        model = True
    except Exception as exc:  # noqa: BLE001 -- readiness must report dependency failures
        logging.getLogger(__name__).warning("Health dependency failed: %s", type(exc).__name__)
    result = Health(ready=database and model, database=database, model=model)
    return JSONResponse(status_code=200 if result.ready else 503,
                        content=result.model_dump())

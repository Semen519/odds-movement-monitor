import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from app.api import auth, forward, history, info, stats
from app.services.stats import StatsMiddleware

app = FastAPI(title="Odds Movement Monitor", description="Прогнозы с личной историей.")
app.include_router(auth.router)
app.include_router(info.router)
app.include_router(forward.router)
app.include_router(history.router)
app.add_middleware(StatsMiddleware, stats=stats.metrics)
app.include_router(stats.router)


@app.exception_handler(SQLAlchemyError)
def database_error(request: Request, exc: SQLAlchemyError) -> JSONResponse:
    logging.getLogger(__name__).error(
        "Ошибка БД при %s %s: %s", request.method, request.url.path, type(exc).__name__
    )
    return JSONResponse(status_code=503, content={"detail": "База данных недоступна"})

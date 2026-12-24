from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Request

from app.api.history_auth import CurrentUser
from app.db.history import delete_history
from app.db.session import SessionDep
from app.schemas.history import ErrorResponse, HistoryDeleted, HistoryPage, HistoryQuery
from app.services.history import history_page

router = APIRouter(
    prefix="/history",
    tags=["История"],
    responses={
        400: {"model": ErrorResponse, "description": "Некорректные параметры запроса"},
        401: {"model": ErrorResponse, "description": "Нет действующего JWT"},
        503: {"model": ErrorResponse, "description": "БД или проверка JWT недоступна"},
    },
)


@router.get("", summary="Получить свои прогнозы, сначала новые")
def get_history(
    user: CurrentUser, session: SessionDep, query: Annotated[HistoryQuery, Query()]
) -> HistoryPage:
    """Фильтры применяются совместно. Время относится к записи прогноза в БД."""
    if (
        query.created_from
        and query.created_to
        and query.created_from >= query.created_to
    ):
        raise HTTPException(
            status_code=400, detail="created_from должен быть раньше created_to"
        )
    return history_page(session, user.id, query)


@router.delete("", summary="Удалить все свои прогнозы")
def clear_history(
    request: Request, user: CurrentUser, session: SessionDep
) -> HistoryDeleted:
    """Удаляет историю только владельца JWT. Фильтры удаления не поддерживаются."""
    if request.query_params:
        raise HTTPException(status_code=400, detail="Удаление не принимает параметры")
    return HistoryDeleted(deleted=delete_history(session, user.id))

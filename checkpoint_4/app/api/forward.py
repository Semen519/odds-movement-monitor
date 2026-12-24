from fastapi import APIRouter

from app.api.history_auth import CurrentUser
from app.db.session import SessionDep
from app.schemas.history import ErrorResponse
from app.schemas.prediction import PredictionRequest, PredictionResponse
from app.services.history import predict_and_save

router = APIRouter(tags=["Прогноз"])


@router.post(
    "/forward",
    summary="Прогноз аномального движения за следующие 10 минут",
    responses={
        401: {"model": ErrorResponse, "description": "Нет действующего JWT"},
        503: {"model": ErrorResponse, "description": "БД или проверка JWT недоступна"},
    },
)
def forward(
    request: PredictionRequest, user: CurrentUser, session: SessionDep
) -> PredictionResponse:
    """Сохраняет входные котировки и результат прогноза в личной истории владельца JWT."""
    return predict_and_save(session, user.id, request)

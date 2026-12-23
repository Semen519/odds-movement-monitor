from fastapi import APIRouter

from app.schemas.prediction import PredictionRequest, PredictionResponse
from app.services.prediction import predict

router = APIRouter()


@router.post("/forward", summary="Прогноз аномального движения за следующие 10 минут")
def forward(request: PredictionRequest) -> PredictionResponse:
    return predict(request)

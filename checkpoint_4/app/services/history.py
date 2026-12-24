from datetime import UTC

from sqlalchemy.orm import Session

from app.db.history import read_history, save_prediction
from app.db.models import Prediction
from app.schemas.history import HistoryItem, HistoryPage, HistoryQuery
from app.schemas.prediction import PredictionRequest, PredictionResponse
from app.services.prediction import predict


def predict_and_save(
    session: Session, user_id: int, request: PredictionRequest
) -> PredictionResponse:
    result = predict(request)
    save_prediction(session, user_id, request, result)
    return result


def history_item(record: Prediction) -> HistoryItem:
    created_at = record.created_at
    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=UTC)
    return HistoryItem(
        id=record.id,
        created_at=created_at.astimezone(UTC),
        request=PredictionRequest.model_validate(record, from_attributes=True),
        result=PredictionResponse.model_validate(record, from_attributes=True),
    )


def history_page(session: Session, user_id: int, query: HistoryQuery) -> HistoryPage:
    total, rows = read_history(session, user_id, query)
    return HistoryPage(
        total=total,
        limit=query.limit,
        offset=query.offset,
        items=[history_item(row) for row in rows],
    )

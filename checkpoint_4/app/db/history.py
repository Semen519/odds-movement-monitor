from datetime import UTC, datetime

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.db.models import Prediction
from app.schemas.history import HistoryQuery
from app.schemas.prediction import PredictionRequest, PredictionResponse


def save_prediction(
    session: Session,
    user_id: int,
    request: PredictionRequest,
    result: PredictionResponse,
) -> None:
    record = Prediction(
        user_id=user_id,
        created_at=datetime.now(UTC),
        **request.model_dump(mode="json"),
        **result.model_dump(),
    )
    session.add(record)
    session.commit()


def read_history(
    session: Session, user_id: int, query: HistoryQuery
) -> tuple[int, list[Prediction]]:
    conditions = [Prediction.user_id == user_id]
    if query.fixture_id is not None:
        conditions.append(Prediction.fixture_id == query.fixture_id)
    if query.bookmaker is not None:
        conditions.append(Prediction.bookmaker == query.bookmaker)
    if query.outcome is not None:
        conditions.append(Prediction.outcome == query.outcome)
    if query.is_anomaly is not None:
        conditions.append(Prediction.is_anomaly == query.is_anomaly)
    if query.created_from is not None:
        conditions.append(Prediction.created_at >= query.created_from.astimezone(UTC))
    if query.created_to is not None:
        conditions.append(Prediction.created_at < query.created_to.astimezone(UTC))

    total = session.scalar(
        select(func.count()).select_from(Prediction).where(*conditions)
    )
    records = session.scalars(
        select(Prediction)
        .where(*conditions)
        .order_by(Prediction.created_at.desc(), Prediction.id.desc())
        .limit(query.limit)
        .offset(query.offset)
    )
    return total or 0, list(records)


def delete_history(session: Session, user_id: int) -> int:
    result = session.connection().execute(
        delete(Prediction).where(Prediction.user_id == user_id)
    )
    session.commit()
    return result.rowcount

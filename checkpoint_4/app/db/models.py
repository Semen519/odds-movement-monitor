from datetime import datetime

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase): # общий родительский класс, от него наследуются User и Prediction. Так SQLAlchemy собирает информацию обо всех описанных таблицах в одном месте в Base.metadata
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True)
    password_hash: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class Prediction(Base):
    __tablename__ = "predictions"
    __table_args__ = (
        Index("ix_predictions_user_time", "user_id", "created_at", "id"),
        Index("ix_predictions_user_fixture", "user_id", "fixture_id"),
        CheckConstraint(
            "anomaly_probability BETWEEN 0 AND 1 AND threshold BETWEEN 0 AND 1",
            name="ck_predictions_probabilities",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE")) #Если удалить самого пользователя из таблицы users, постгрес автоматически удалит связанные с ним прогнозы
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    fixture_id: Mapped[str]
    bookmaker: Mapped[str]
    outcome: Mapped[str]
    minutes_to_kickoff: Mapped[int]
    price: Mapped[float]
    margin: Mapped[float]
    p: Mapped[float]
    p_previous_5m: Mapped[float | None]
    p_previous_10m: Mapped[float | None]
    p_previous_30m: Mapped[float | None]
    others: Mapped[list[dict[str, str | float | None]]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql")
    )

    anomaly_probability: Mapped[float]
    threshold: Mapped[float]
    is_anomaly: Mapped[bool]
    horizon_minutes: Mapped[int]

from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from app.schemas.prediction import Bookmaker, PredictionRequest, PredictionResponse


class HistoryQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fixture_id: str | None = Field(default=None, min_length=1)
    bookmaker: Bookmaker | None = None
    outcome: Literal["home", "draw", "away", "over_2.5"] | None = None
    is_anomaly: bool | None = None
    created_from: AwareDatetime | None = Field(
        None, description="Начало периода включительно"
    )
    created_to: AwareDatetime | None = Field(
        None, description="Конец периода не включается"
    )
    limit: int = Field(20, ge=1, le=100)
    offset: int = Field(0, ge=0)


class HistoryItem(BaseModel):
    id: int
    created_at: AwareDatetime
    request: PredictionRequest
    result: PredictionResponse


class HistoryPage(BaseModel):
    total: int = Field(description="Количество записей после фильтрации до пагинации")
    limit: int
    offset: int
    items: list[HistoryItem]


class HistoryDeleted(BaseModel):
    deleted: int


class ErrorResponse(BaseModel):
    detail: str

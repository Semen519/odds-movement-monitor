from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

Bookmaker = Literal["bet365", "pinnacle", "sbobet", "singbet"]
Probability = Annotated[float, Field(gt=0, lt=1)]


class Quote(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    bookmaker: Bookmaker
    p: Probability = Field(description="Вероятность исхода без маржи")
    p_previous_10m: Probability | None = None


class PredictionRequest(Quote):
    fixture_id: str = Field(min_length=1)
    outcome: Literal["home", "draw", "away", "over_2.5"]
    minutes_to_kickoff: int = Field(gt=10, le=1440, multiple_of=5)
    price: float = Field(gt=1)
    margin: float = Field(gt=-1)
    p_previous_5m: Probability | None = None
    p_previous_30m: Probability | None = None
    others: list[Quote] = Field(default_factory=list, max_length=3)

    @model_validator(mode="after")
    def unique_bookmakers(self) -> Self:
        names = [self.bookmaker, *(q.bookmaker for q in self.others)]
        if len(set(names)) != len(names):
            raise ValueError("Букмекеры не должны повторяться")
        return self


class PredictionResponse(BaseModel):
    anomaly_probability: float
    threshold: float
    is_anomaly: bool
    horizon_minutes: int = 10

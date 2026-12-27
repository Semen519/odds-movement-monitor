from pydantic import BaseModel, Field


class Latency(BaseModel):
    samples: int
    p50: float | None
    p95: float | None
    p99: float | None


class Stats(BaseModel):
    total_requests: int = Field(description="Всего запросов с запуска процесса")
    client_errors: int = Field(description="Ответы 4xx")
    server_errors: int = Field(description="Ответы 5xx")
    response_time_ms: Latency = Field(
        description="Квантили в миллисекундах за последние 1000 запросов. До первого запроса — null."
    )

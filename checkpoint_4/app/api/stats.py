from fastapi import APIRouter

from app.schemas.stats import Stats
from app.services.stats import RequestStats

router = APIRouter(tags=["Сервис"])
metrics = RequestStats()


@router.get("/stats", summary="Статистика вызовов API и время ответа")
def stats() -> Stats:
    """Общие показатели процесса без запросов к /stats, /health и документации."""
    return metrics.snapshot()

# Чекпойнт 4. Прогноз движения линии

`POST /forward` оценивает вероятность аномального движения за следующие 10 минут.

| Участник | Код | Задачи |
|---|---|---|
| 1. ML | `app/ml`, `schemas/prediction.py`, `services/prediction.py`, `api/forward.py` | Обучение, признаки, `POST /forward` |
| 2. БД | `app/db`, `migrations`, `api/history.py` | PostgreSQL, Alembic, запись прогнозов, `GET /history` с фильтрами и пагинацией, `DELETE /history` по JWT |
| 3. API | `app/main.py`, `app/core`, `api/auth.py`, `api/info.py` | JWT, регистрация, вход, `GET /info`, `GET /health`, настройки |
| 4. Инфраструктура | `api/stats.py`, `tests`, Docker Compose, `pyproject.toml` | `GET /stats`, квантили времени ответа, контейнеры и проверки |

## Локальный запуск ML-части

Из `checkpoint_4` в виртуальном окружении Python 3.11:

```sh
python -m pip install -e '.[dev]'
python -m uvicorn app.main:app
```

[Swagger](http://127.0.0.1:8000/docs) · [Пример запроса](example.json)

```sh
curl http://127.0.0.1:8000/forward -H 'Content-Type: application/json' -d @example.json
```

`p` — вероятность без маржи. В `others` передайте тот же исход у других букмекеров на тот же момент. Пропущенные значения признаков заполняются медианами train.

Логистическая регрессия из чекпойнта 3 обучена на `home`, `draw`, `away`, `over_2.5`. Порог выбран по максимуму F1 на validation. Модель уже в `artifacts/model.joblib`. Повторное обучение — `python -m app.ml.train`.

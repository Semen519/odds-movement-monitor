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
curl http://127.0.0.1:8000/forward -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d @example.json
```

`p` — вероятность без маржи. В `others` передайте тот же исход у других букмекеров на тот же момент. Пропущенные значения признаков заполняются медианами train.

Логистическая регрессия из чекпойнта 3 обучена на `home`, `draw`, `away`, `over_2.5`. Порог выбран по максимуму F1 на validation. Модель уже в `artifacts/model.joblib`. Повторное обучение — `python -m app.ml.train`.

## Регистрация и вход

После настройки PostgreSQL и `.env` выполните `python -m alembic upgrade head`.
Пароль хранится как хеш Argon2. JWT действует 30 минут; срок задаётся через
`ACCESS_TOKEN_EXPIRE_MINUTES`. Ключ `JWT_SECRET_KEY` должен содержать минимум 32 байта.

```sh
curl -X POST http://127.0.0.1:8000/auth/register -H 'Content-Type: application/json' -d '{"username":"diana","password":"long-password"}'
curl -X POST http://127.0.0.1:8000/auth/login -H 'Content-Type: application/json' -d '{"username":"diana","password":"long-password"}'
```

Скопируйте `access_token` в Authorize в `/docs` без префикса Bearer.
Для curl задайте TOKEN полученным токеном:

```sh
curl http://127.0.0.1:8000/forward -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' --data-binary @example.json
curl http://127.0.0.1:8000/history -H "Authorization: Bearer $TOKEN"
```

Публичный `/info` описывает модель; `/health` проверяет БД и загрузку модели,
возвращая 200 при готовности и 503 при сбое.

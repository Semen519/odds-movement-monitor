# Чекпойнт 4. Прогноз движения линии

`POST /forward` оценивает вероятность аномального движения за следующие 10 минут.

| Участник | Код | Задачи |
|---|---|---|
| 1. ML | `app/ml`, `schemas/prediction.py`, `services/prediction.py`, `api/forward.py` | Обучение, признаки, `POST /forward` |
| 2. БД | `app/db`, `migrations`, `api/history.py` | PostgreSQL, Alembic, запись прогнозов, `GET /history` с фильтрами и пагинацией, `DELETE /history` по JWT |
| 3. API | `app/main.py`, `app/core`, `api/auth.py`, `api/info.py` | JWT, регистрация, вход, `GET /info`, `GET /health`, настройки |
| 4. Инфраструктура | `api/stats.py`, `tests`, Docker Compose, `pyproject.toml` | `GET /stats`, квантили времени ответа, контейнеры и проверки |

## Запуск в Docker Compose

Из каталога `checkpoint_4` создайте локальный `.env` из [.env.example](.env.example).
Если файл уже есть, проверьте его значения. Для первого запуска команда ниже
генерирует два разных секрета и отказывается перезаписывать существующий файл.
Нужны Python 3 и Docker Compose v2.

```sh
python -c "from pathlib import Path; import secrets; s=Path('.env.example').read_text(encoding='utf-8'); open('.env','x',encoding='utf-8').write(s.replace('POSTGRES_PASSWORD=', 'POSTGRES_PASSWORD='+secrets.token_hex(24),1).replace('JWT_SECRET_KEY=', 'JWT_SECRET_KEY='+secrets.token_hex(32),1))"
docker compose up --build -d --wait
curl http://127.0.0.1:8000/info
curl http://127.0.0.1:8000/stats
```

При ручной настройке используйте URL-безопасный пароль БД (например, hex)
и случайный ключ JWT длиной от 32 байт. Не коммитьте `.env`.
Compose подставляет хост `db` вместо локального `localhost`, ждёт готовности
PostgreSQL 16 и запускает миграции Alembic перед стартом API.
Откройте [Swagger UI](http://127.0.0.1:8000/docs). Для прогноза пройдите
[регистрацию и вход](#регистрация-и-вход). При запуске через Compose
повторно выполнять миграции вручную не нужно.
Логи доступны через `docker compose logs api db`. Команда `docker compose down`
останавливает сервисы, сохраняя данные в томе PostgreSQL.

## Статистика и проверки

Публичный `GET /stats` показывает общее число вызовов, количество ответов 4xx
и 5xx с момента запуска процесса. Квантили p50, p95 и p99 вычисляются
линейной интерполяцией по последним 1000 ответам. Время в миллисекундах
измеряется от входа в middleware до отправки последней части тела ответа.
До первого вызова квантили равны `null`. Запросы к статистике, проверке
готовности и документации исключены. Метрики хранятся в памяти одного
процесса и сбрасываются при перезапуске. Тела запросов и токены не сохраняются
в метриках.

В виртуальном окружении из `checkpoint_4` выполните

```sh
python -m pip install -e '.[dev]'
python -m ruff check .
python -m mypy .
python -m pytest -q
```

Тесты по умолчанию используют временную SQLite. Для проверки с PostgreSQL
задайте `TEST_DATABASE_URL` по [инструкции](README_DB.md).

## Локальный запуск без Docker

Сначала настройте PostgreSQL и .env по [инструкции](README_DB.md).

Из `checkpoint_4` в виртуальном окружении Python 3.11:

```sh
python -m pip install -e '.[dev]'
python -m alembic upgrade head
python -m uvicorn app.main:app
```

[Swagger](http://127.0.0.1:8000/docs) · [Пример запроса](example.json)

```sh
curl http://127.0.0.1:8000/forward -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d @example.json
```

`p` — вероятность без маржи. В `others` передайте тот же исход у других букмекеров на тот же момент. Пропущенные значения признаков заполняются медианами train.

Логистическая регрессия из чекпойнта 3 обучена на `home`, `draw`, `away`, `over_2.5`. Порог выбран по максимуму F1 на validation. Модель уже в `artifacts/model.joblib`. Повторное обучение — `python -m app.ml.train`.

## Регистрация и вход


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

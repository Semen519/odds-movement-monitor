# Чекпойнт 4. Прогноз движения линии

`POST /forward` оценивает вероятность аномального движения за следующие 10 минут.

| Участник | Код | Задачи |
|---|---|---|
| 1. ML | `app/ml`, `schemas/prediction.py`, `services/prediction.py`, `api/forward.py` | Обучение, признаки, `POST /forward` |
| 2. БД | `app/db`, `migrations`, `api/history.py`, `services/history.py`, `schemas/history.py` | PostgreSQL, Alembic, запись прогнозов, [личная история и её удаление](#база-данных-и-история-прогнозов) |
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

По умолчанию тесты применяют миграции к временной базе SQLite.
Для проверки на PostgreSQL задайте в окружении `TEST_DATABASE_URL` с адресом
тестовой базы вида `postgresql+psycopg://user:password@host:5432/dbname`.
Пользователю БД нужны права на создание схем. Для каждого теста с БД
[фикстура](tests/conftest.py) создаёт отдельную схему и удаляет её после проверки.

## Локальный запуск без Docker

Создайте базу PostgreSQL и пользователя с правом создавать в ней таблицы.
В `checkpoint_4/.env` по образцу [.env.example](.env.example) укажите
`POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` и `JWT_SECRET_KEY` (от 32 байт).
Шаблон `DATABASE_URL` подставляет имя базы, логин и пароль для подключения к `localhost:5432`.
Если PostgreSQL запущен на другом хосте или порту, измените адрес в `DATABASE_URL`.

В виртуальном окружении Python 3.11 из каталога `checkpoint_4` установите
зависимости, примените миграции, проверьте соответствие схемы моделям и запустите API.

```sh
python -m pip install -e '.[dev]'
python -m alembic upgrade head
python -m alembic check
python -m uvicorn app.main:app
```

[Swagger](http://127.0.0.1:8000/docs) · [Пример запроса](example.json)

Перед первым прогнозом пройдите [регистрацию и вход](#регистрация-и-вход).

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
Для примеров с curl выполните `read -rs TOKEN` в Bash или Zsh, вставьте токен
и нажмите Enter. Затем отправьте прогноз из каталога `checkpoint_4` в том же терминале.

```sh
curl http://127.0.0.1:8000/forward -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' --data-binary @example.json
```

Публичный `/info` описывает модель; `/health` проверяет БД и загрузку модели,
возвращая 200 при готовности и 503 при сбое.

## База данных и история прогнозов

[Модели SQLAlchemy ORM](app/db/models.py) описывают две связанные таблицы
PostgreSQL. [Миграция Alembic](migrations/versions/0001_users_predictions.py)
создаёт их и добавляет индексы для поиска прогнозов пользователя по времени и матчу.

Таблица `users`: Идентификатор пользователя, уникальный логин, хеш пароля и время регистрации

Таблица `predictions`: Время записи, матч, букмекер, исход, входные котировки и результат модели

Для прогноза, просмотра и очистки истории нужен действующий JWT. Без него API
возвращает `401`. Через `Depends` FastAPI передаёт обработчику [сессию БД](app/db/session.py)
и [текущего пользователя](app/api/history_auth.py). Внешний ключ `predictions.user_id`
связывает каждый прогноз с записью в `users`.

При `POST /forward` [сервис](app/services/history.py) вычисляет прогноз и
[сохраняет](app/db/history.py) запрос и результат в одной записи. API возвращает
прогноз после подтверждения транзакции. При ошибке записи в БД транзакция
откатывается, а API возвращает `503`.

### Просмотр истории

`GET /history` возвращает прогнозы владельца JWT от новых к старым.

- Фильтры `fixture_id`, `bookmaker`, `outcome` и `is_anomaly` можно сочетать.
- По времени записи выбираются прогнозы с `created_from` включительно до `created_to`
- `limit` задаёт размер страницы от 1 до 100, `offset` - число пропускаемых записей.
  По умолчанию сервис возвращает первые 20 записей.

### Очистка истории

**`DELETE /history` удаляет все прогнозы владельца JWT.** Фильтры удаления
не поддерживаются. Учётная запись и прогнозы других пользователей сохраняются.

```sh
curl -X DELETE http://127.0.0.1:8000/history -H "Authorization: Bearer $TOKEN"
```

Если в истории был один прогноз, ответ будет `{"deleted":1}`. При повторном
удалении пустой истории сервис вернёт `{"deleted":0}`.

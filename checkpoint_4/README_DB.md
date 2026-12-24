# Чекпойнт 4 · PostgreSQL и история прогнозов

Каждый успешный `POST /forward` сохраняет входные котировки и результат модели
в истории владельца JWT. Просматривать и удалять можно только свои прогнозы.

## Быстрая проверка

Запускайте команды из `checkpoint_4`. Для тестов достаточно Python 3.11.
По умолчанию pytest создаёт временную БД SQLite, применяет миграции Alembic
и выпускает тестовые JWT. Docker, файл `.env` и запущенный API для этого не нужны.

```sh
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
python -m pytest -q
python -m ruff check .
python -m mypy .
```

[tests/conftest.py](tests/conftest.py) подготавливает БД и двух пользователей.
Для клиента из [tests/test_forward.py](tests/test_forward.py) фикстура добавляет
JWT к запросам. [tests/test_history.py](tests/test_history.py) проверяет миграции,
запись и чтение прогнозов, фильтры, пагинацию, удаление, изоляцию пользователей,
ошибки авторизации и откат при сбое записи.

Проверить прогноз и его сохранение можно отдельно.

```sh
python -m pytest -q tests/test_history.py::test_record_and_read_prediction
```

## Запуск API с PostgreSQL

1. Подготовьте пустую базу PostgreSQL и пользователя с правом создавать таблицы.
2. Создайте `.env` из [.env.example](.env.example). Если файл уже есть, сохраните
   его и проверьте настройки. Переменные окружения имеют приоритет над файлом.
3. Укажите реквизиты подключения и ключ JWT. Не добавляйте `.env` в Git.

| Переменная | Значение |
|---|---|
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | Имя базы, пользователь и пароль для строки подключения из шаблона. |
| `DATABASE_URL` | Шаблон рассчитан на `localhost:5432`. Для другого сервера укажите полный адрес вида `postgresql+psycopg://user:password@host:5432/dbname`. |
| `JWT_SECRET_KEY` | Общий ключ выпуска и проверки токенов длиной от 32 байт. Для локальной разработки сгенерируйте ключ командой `python -c 'import secrets; print(secrets.token_hex(32))'`. |

Примените миграции, проверьте соответствие схемы ORM-моделям и запустите API.

```sh
python -m alembic upgrade head
python -m alembic check
python -m uvicorn app.main:app
```

В общей сборке Docker Compose запускайте миграции после готовности PostgreSQL
и до старта API. В `DATABASE_URL` внутри контейнера API укажите имя сервиса
PostgreSQL из Compose, например `db`.

### Тесты на PostgreSQL

Для проверки на PostgreSQL задайте `TEST_DATABASE_URL` с драйвером
`postgresql+psycopg`. Тестам нужно право создавать схемы. Для каждого теста,
который обращается к БД, фикстура создаёт отдельную схему со случайным именем
и удаляет её при завершении. Следующая команда использует БД из настроек
приложения. Выполняйте её с тестовой базой.

```sh
TEST_DATABASE_URL="$(python -c 'from app.db.session import database_url; print(database_url().render_as_string(hide_password=False))')" \
  python -m pytest -q
```

## Авторизация и примеры запросов

Все три маршрута требуют JWT. В этой ветке реализована проверка токена.
Регистрация доступна через POST /auth/register, выдача JWT — POST /auth/login.
Примеры приведены в README.md.

Для интеграции используйте модель `app.db.models.User` с уникальным `username`
до 64 символов и хешем пароля в `password_hash`. Проверка ожидает подпись HS256,
поле `sub=str(user.id)`, срок действия `exp` и существующую запись в `users`.

В [Swagger UI](http://127.0.0.1:8000/docs) нажмите **Authorize** и вставьте
действующий JWT без префикса Bearer. Для curl во втором терминале откройте
`checkpoint_4`, выполните команду ниже и введите токен тестового пользователя.
Ввод скрыт. Нажмите Enter, чтобы продолжить.

```sh
read -rs TOKEN
```

Отправьте прогноз и запросите историю в том же терминале.

```sh
BASE=http://127.0.0.1:8000
curl -sS "$BASE/forward" -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' --data-binary @example.json

curl -sS "$BASE/history?bookmaker=bet365&is_anomaly=false&limit=10&offset=0" \
  -H "Authorization: Bearer $TOKEN"
```

Для [example.json](example.json) модель возвращает риск около `0.017214`,
порог `0.043220` и `is_anomaly=false`. После первого прогноза нового пользователя
история содержит одну запись.

**Следующая команда удаляет всю историю владельца токена.** Если в истории
был один прогноз, ответ будет `{"deleted":1}`. При повторном удалении — `{"deleted":0}`.

```sh
curl -sS -X DELETE "$BASE/history" -H "Authorization: Bearer $TOKEN"
```

## Контракт истории

| Маршрут | Результат |
|---|---|
| `POST /forward` | Сохраняет входные котировки и результат в одной записи. Возвращает `PredictionResponse` после успешной записи в БД. |
| `GET /history` | Возвращает `total`, `limit`, `offset`, `items`. У каждой записи есть `id`, `created_at` в UTC, `request` и `result`. Новые записи идут первыми. При совпадении времени первым идёт больший ID. |
| `DELETE /history` | Удаляет все записи текущего пользователя. Параметры запроса запрещены. |

Фильтры чтения можно совмещать. Поддерживаются `fixture_id`, `bookmaker`,
`outcome`, `is_anomaly`, `created_from` (включительно) и `created_to` (исключительно).
Границы относятся ко времени сохранения прогноза и требуют часового пояса,
например `2026-12-01T10:00:00Z`. По умолчанию `limit=20`, `offset=0`.
Допустимы от 1 до 100 записей на страницу. `total` учитывает фильтры до пагинации.

Успешные ответы имеют код 200. Ошибочный интервал или параметры удаления дают
400, отсутствующий или недействительный JWT даёт 401, неверные поля запроса
дают 422. При недоступной БД или ненастроенном секрете API возвращает 503.

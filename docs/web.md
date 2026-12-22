# RecSys API: запуск и разработка

Авторы сервиса:
* [@tt_kalmanova](https://t.me/tt_kalmanova) — база данных: модели, миграции Alembic, история и статистика
* [@ivdubinin](https://t.me/ivdubinin) — каркас API, JWT-авторизация и тесты
* [@aint2real](https://t.me/aint2real) — модели рекомендаций, загрузка артефактов из S3, эксперименты
* [@filkin_go_on](https://t.me/filkin_go_on) — инфраструктура: конфигурация, Docker, CI, линтеры

Асинхронный сервис рекомендаций на **FastAPI**: JWT-аутентификация с ролями (`customer`, `admin`),
три модели (`top_popular`, `svd`, `elsa`), история запросов и статистика в PostgreSQL,
миграции через Alembic, запуск в Docker Compose.

---

## 1. Установка зависимостей через `uv`

Синхронизация окружения по `pyproject.toml` и `uv.lock`:

Для локального запуска, тестов и проверок кода:

```bash
uv sync
```

Файл окружения. Все настройки и секреты задаются через `.env`:

```bash
cp .env.example .env
```

Что заполнить в `.env`:
* `SECRET_KEY` — случайная строка не короче 32 символов. Для генерации можно использовать:
  `python -c "import secrets; print(secrets.token_urlsafe(32))"`
* `CUSTOMER_PASSWORD`, `ADMIN_PASSWORD`, `POSTGRES_PASSWORD` — свои пароли
* `S3_*` — доступ к хранилищу моделей

Без `SECRET_KEY`, паролей пользователей и `DATABASE_URL` приложение не запустится.

---

## 2. Запуск в Docker (основной способ)

```bash
docker compose up --build
```

Поднимаются три сервиса по очереди:
1. `postgres` — база данных; следующий шаг ждёт, пока она пройдёт healthcheck;
2. `migrations` — применяет миграции (`alembic upgrade head`) и завершается;
3. `app` — API на `http://localhost:8000`, стартует только после успешных миграций.

Проверка: `http://localhost:8000/docs`, `GET /health` → `{"status": "ok"}`.

### Docker команды

| Команда                                                 | Что делает                                                      |
|:--------------------------------------------------------|:----------------------------------------------------------------|
| `docker compose ps -a`                                  | статус сервисов                                                 |
| `docker compose logs -f app`                            | логи приложения                                                 |
| `docker compose logs migrations`                        | логи миграций                                                   |
| `docker compose exec postgres psql -U recsys -d recsys` | консоль БД                                                      |
| `docker compose stop`                                   | остановить без удаления контейнеров                             |
| `docker compose start`                                  | запустить остановленные контейнеры заново                       |
| `docker compose down`                                   | остановить и удалить контейнеры                                 |
| `docker compose down -v`                                | то же + удалить тома: **база и скачанные модели будут удалены** |

После изменения кода запускайте с `--build`, иначе поднимется старый образ.

### Данные

| Том | Что хранит |
| :--- | :--- |
| `pgdata` | данные PostgreSQL |
| `model_cache` | артефакты моделей (`/app/artifacts` в контейнере) |

`POSTGRES_PASSWORD` применяется только при первом создании тома `pgdata`.
Если поменяли пароль — `docker compose down -v`.

С хоста PostgreSQL доступен на порту **5433**, чтобы не конфликтовать с локальным Postgres.

---

## 3. Локальный запуск для разработки

Приложению нужны PostgreSQL и модели, поэтому база поднимается в Docker, а API локально с автоперезагрузкой.

1. Поднять базу:
   ```bash
   docker compose up -d postgres
   ```
2. Проверить в `.env` порт **5433**:
    `DATABASE_URL=postgresql+asyncpg://recsys:<пароль>@localhost:5433/recsys`
3. Применить миграции:
   ```bash
   uv run alembic upgrade head
   ```
4. Модели: заполнить `S3_*` в `.env` (скачаются в `./artifacts` при старте) или положить файлы в `./artifacts` вручную.
5. Запустить:
   ```bash
   uv run uvicorn app.main:app --reload
   ```

API будет доступен на `http://localhost:8000`.

---

## 4. Swagger и OpenAPI-схема

FastAPI генерирует документацию автоматически из Pydantic-схем и аннотаций типов:

* **Swagger UI:** `http://localhost:8000/docs`
* **ReDoc:** `http://localhost:8000/redoc`
* **OpenAPI JSON:** `http://localhost:8000/openapi.json`

Как пользоваться авторизацией в Swagger UI:
1. Вызови `POST /auth/login` с логином и паролем из `.env`
   (`CUSTOMER_USERNAME` / `CUSTOMER_PASSWORD` или `ADMIN_USERNAME` / `ADMIN_PASSWORD`).
2. Скопируй `access_token` из ответа.
3. Нажми **Authorize** вверху страницы и вставь токен (без слова `Bearer `).

Экспорт OpenAPI-схемы в файл для Postman / генераторов клиентов:

```bash
uv run python -c "import json; from app.main import app; print(json.dumps(app.openapi(), indent=2, ensure_ascii=False))" > openapi.json
```

---

## 5. Реализованные методы (эндпоинты)

| Метод | Путь | Доступ | Описание                                                                                                                                         |
| :--- | :--- | :--- |:-------------------------------------------------------------------------------------------------------------------------------------------------|
| `GET` | `/health` | Публичный | Проверка работоспособности сервиса (`{"status": "ok"}`).                                                                                         |
| `GET` | `/info` | Публичный | Метаданные сервиса (`app_name`, `version`, `default_model_name`).                                                                                |
| `POST` | `/auth/login` | Публичный | Проверка логина/пароля из конфига и выдача JWT (`access_token`).                                                                                 |
| `POST` | `/forward` | JWT (`customer`, `admin`) | Получение рекомендаций (`user_id`, `top_k`, `model_name`). Доступные модели `top_popular`, `svd`, `elsa`, по умолчанию — из `DEFAULT_MODEL_NAME` |
| `GET` | `/history` | JWT (`customer`, `admin`) | История запросов с фильтрацией (`user_id`, `model_name`) и пагинацией (`limit`, `offset`).                                                       |
| `DELETE` | `/history` | JWT (`admin`) | Удаление истории (опционально по `user_id`). Для роли `customer` возвращает `403`.                                                               |
| `GET` | `/stats` | JWT (`customer`, `admin`) | Статистика запросов: число запросов/пользователей/айтемов, среднее и p50/p90 времени инференса и ответа (фильтр `model_name`).                   |
| `GET` | `/experiments` | JWT (`customer`, `admin`) | Список сохранённых в PostgreSQL экспериментов, версий моделей, параметров и метрик качества.                                                     |
| `GET` | `/experiments/{model_name}` | JWT (`customer`, `admin`) | Информация о конкретной модели. Необязательный параметр model_version, по умолчанию v1.                                                                                                                |

---

## 6. Проверка кода

Один раз включить pre-commit. Тогда при каждом `git commit`
автоматически запускаются ruff, mypy и базовые проверки файлов:

```bash
uv run pre-commit install
```

Проверки можно запустить руками через pre-commit после установки:

```bash
uv run pre-commit run --all-files
```

Без pre-commit те же проверки можно запустить отдельно, по порядку:

```bash
uv run ruff format .
uv run ruff check .
uv run mypy app tests
```

---

## 7. Запуск тестов

Запуск набора тестов через `pytest`:

```bash
uv run pytest -v
```

* `tests/test_api.py` — эндпоинты: `/info`, `/health`, логин, `/forward`, `/history`, `401` / `403` / `422`
* `tests/test_ml.py` — модели и их загрузка из артефактов
* `tests/test_storage.py` — скачивание артефактов из S3 (с моками)

БД и S3 в тестах подменяются, запуск не требует Docker и ключей.

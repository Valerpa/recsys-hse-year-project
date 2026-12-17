# RecSys API (Участник 3: каркас API, JWT-авторизация и тесты)

Асинхронное учебное приложение на **FastAPI** с JWT-аутентификацией, проверкой ролей (`customer`, `admin`), эндпоинтами рекомендаций, историей запросов и автотестами на `pytest`.

---

## 1. Установка зависимостей через `uv`

Синхронизация окружения по `pyproject.toml` и `uv.lock`:

```bash
uv sync
```

Если нужно доставить пакеты вручную:

```bash
uv add fastapi uvicorn pydantic-settings "pyjwt[crypto]" passlib[bcrypt]
uv add --dev pytest httpx2
```

Подготовка файла окружения (дефолтные настройки и тестовые пользователи лежат в `.env.example`):

```bash
cp .env.example .env
```

---

## 2. Запуск проекта

Локальный запуск сервера разработки с автоперезагрузкой:

```bash
uv run uvicorn app.main:app --reload
```

По умолчанию приложение поднимается на `http://127.0.0.1:8000`.

Запуск с поддержкой порта и хоста из переменных окружения
```bash
uv run python -m app.main
```

Запуск с дев перезагрузкой и с поддержкой порта и хоста из переменных окружения
```
APP_PORT=18000 uv run uvicorn app.main:app --host 0.0.0.0 --port 18000 --reload
```

---

## 3. Swagger и OpenAPI-схема

FastAPI генерирует документацию автоматически из Pydantic-схем и аннотаций типов:

* **Swagger UI:** `http://127.0.0.1:8000/docs`
* **ReDoc:** `http://127.0.0.1:8000/redoc`
* **OpenAPI JSON:** `http://127.0.0.1:8000/openapi.json`

Как пользоваться авторизацией в Swagger UI:
1. Вызови `POST /auth/login` с логином и паролем из `.env` (`customer` / `customer123` или `admin` / `admin123`).
2. Скопируй `access_token` из ответа.
3. Нажми **Authorize** вверху страницы и вставь токен (без слова `Bearer `).

Экспорт OpenAPI-схемы в файл для Postman / генераторов клиентов:

```bash
uv run python -c "import json; from app.main import app; print(json.dumps(app.openapi(), indent=2, ensure_ascii=False))" > openapi.json
```

---

## 4. Реализованные методы (эндпоинты)

| Метод | Путь | Доступ | Описание |
| :--- | :--- | :--- | :--- |
| `GET` | `/health` | Публичный | Проверка работоспособности сервиса (`{"status": "ok"}`). |
| `GET` | `/info` | Публичный | Метаданные сервиса (`app_name`, `version`, `default_model_name`). |
| `POST` | `/auth/login` | Публичный | Проверка логина/пароля из конфига и выдача JWT (`access_token`). |
| `POST` | `/forward` | JWT (`customer`, `admin`) | Получение рекомендаций (`user_id`, `top_k`, `model_name`). |
| `GET` | `/history` | JWT (`customer`, `admin`) | История запросов с фильтрацией (`user_id`, `model_name`) и пагинацией (`limit`, `offset`). |
| `DELETE` | `/history` | JWT (`admin`) | Удаление истории (опционально по `user_id`). Для роли `customer` возвращает `403`. |

---

## 5. Проверка кода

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

## 6. Запуск тестов

Запуск набора тестов через `pytest`:

```bash
uv run pytest -v
```

Что проверяют тесты в `tests/test_api.py`:
* `GET /info` и `GET /health`
* Успешный логин и вызов `POST /forward` с указанием `model_name`
* `401` при отсутствии токена и при протухшем JWT-токене
* `422` при ошибках валидации входных данных

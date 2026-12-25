# My Angry Pony
[![CI](https://github.com/1111111111666/My-Angry-Pony/actions/workflows/ci.yml/badge.svg)](https://github.com/1111111111666/My-Angry-Pony/actions/workflows/ci.yml)

Браузерная 2D-аркада в стиле Angry Birds и My Little Pony: игрок стреляет пони из рогатки по врагам в комнатах замка. При попадании в окно взрыв срабатывает внутри комнаты. Есть три уровня, специальные способности Pinkie Pie и комбо с Fluttershy, аккаунты, сохранение прогресса и таблица лидеров.

## Технологии

- Frontend: HTML5, CSS3, JavaScript, Canvas 2D.
- Backend: Python, FastAPI, SQLAlchemy.
- База данных: PostgreSQL.
- Авторизация: JWT Access/Refresh, bcrypt.
- Запуск: Docker Compose.
- Документация API: Swagger UI `/docs`

## Запуск через Docker

Понадобится только [Docker Desktop](https://www.docker.com/products/docker-desktop/).

1. Скачать проект через **Code → Download ZIP** или получить всю папку целиком.
2. Распаковать архив и открыть терминал в папке с `docker-compose.yml`.
3. Создать локальный `.env` из примера и заменить в нём `SECRET_KEY` на длинное случайное значение:

```powershell
Copy-Item .env.example .env
```

Файл `.env` добавлен в `.gitignore` и не должен попадать в Git.

4. Выполнить:

```bash
docker compose up --build -d
```

5. Открыть:

- Игра: http://localhost:8000
- Swagger UI: http://localhost:8000/docs
- pgAdmin (тестовая БД): http://localhost:5050

При первом запуске Docker скачает PostgreSQL и зависимости Python. Аккаунты, прогресс и рейтинг сохраняются в volume `postgres_data`.

Backend использует отдельную базу `my_angry_pony_test`. Сервис `seed`
идемпотентно создаёт тестовых пользователей, рекорды и эталонные сессии, а
pgAdmin автоматически регистрирует подключение к этой базе. Учётные данные и
команды описаны в [TEST_DATABASE.md](TEST_DATABASE.md).

## Управление контейнерами

Остановить игру с сохранением базы:

```bash
docker compose down
```

Запустить снова:

```bash
docker compose up -d
```

Удалить игру вместе с базой:

```bash
docker compose down -v
```

Если порт `8000` занят, изменить в `docker-compose.yml` строку `"8000:8000"` на `"8001:8000"` и открыть http://localhost:8001.

## Структура

```text
backend/app/       FastAPI, авторизация, SQLAlchemy, игровая логика
frontend/          HTML, CSS, JavaScript и Canvas-игра
docker-compose.yml PostgreSQL и backend
```

# My Angry Pony

Браузерная 2D-аркада: стреляем пони из рогатки по замку и освобождаем комнаты от врагов.

Frontend написан на HTML, CSS и JavaScript. Backend — FastAPI и PostgreSQL. Аккаунты, JWT-сессии, уровни, результаты выстрелов, прогресс и таблица лидеров хранятся на сервере.

## Запуск в Docker

Из корня проекта:

```bash
docker compose up --build
```

После запуска:

- игра: http://localhost:8000
- Swagger API: http://localhost:8000/docs
- health-check: http://localhost:8000/api/health

Остановить контейнеры:

```bash
docker compose down
```

Остановить и удалить локальную базу:

```bash
docker compose down -v
```

## База данных

Таблицы создаются автоматически при первом запуске backend:

- `users` — пользователи;
- `sessions` — refresh-сессии, активная партия и состояние игры;
- `progress` — лучший результат и прохождение каждого уровня.

Повторно таблицы не удаляются и данные сохраняются в Docker volume `postgres_data`.

## Управление

- Выберите пони внизу игрового поля.
- Зажмите кнопку мыши или палец рядом с рогаткой.
- Оттяните пони назад и отпустите.
- Попадание в окно запускает взрыв внутри комнаты.
- Кнопка `?` открывает правила, `Ⅱ` ставит игру на паузу.

## Структура

```text
frontend/
├── index.html
├── css/style.css
├── js/
│   ├── api.js
│   ├── ballistics.js
│   ├── config.js
│   ├── game.js
│   └── ui.js
└── assets/
    ├── enemies/  # enemy1–enemy4
    └── ponies/   # спрайты героев

backend/
├── Dockerfile
├── requirements.txt
└── app/
    ├── main.py        # FastAPI-маршруты и раздача frontend
    ├── auth.py        # JWT, bcrypt, сессии
    ├── models.py      # таблицы SQLAlchemy
    ├── db.py          # подключение к PostgreSQL
    ├── game_logic.py  # серверный расчёт выстрела
    └── level_data.py  # уровни и параметры пони
```

На телефоне интерфейс автоматически поворачивается в горизонтальный игровой режим.

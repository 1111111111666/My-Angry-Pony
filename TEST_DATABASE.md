# Тестовая база My Angry Pony

Сервис `seed` создаёт базу `my_angry_pony_test` и идемпотентно заполняет её
данными для ручного тестирования. Backend использует эту же базу.

## Запуск

```powershell
docker compose up --build -d
```

Адреса:

- игра: <http://localhost:8000>;
- Swagger: <http://localhost:8000/docs>;
- pgAdmin: <http://localhost:5050>.

Вход в pgAdmin:

- email: `admin@example.com`;
- пароль: `Admin123!`.

Сервер `My Angry Pony - Test DB` уже зарегистрирован в pgAdmin. При первом
подключении введите пароль PostgreSQL `pony` и при необходимости отметьте
«Save password».

## Основные пользователи

Пароль всех пользователей ниже: `TestPass123!`.

| Email | Логин | Назначение |
|---|---|---|
| `player.a@example.com` | `seed_player_a` | Два завершённых уровня, незавершённый уровень 3, активная и отозванная сессии |
| `player.b@example.com` | `seed_player_b` | Два завершённых уровня |
| `player.c@example.com` | `seed_player_c` | Только незавершённая запись, не должен попадать в рейтинг |
| `leader01@example.com` … `leader10@example.com` | `seed_leader_01` … `seed_leader_10` | Двенадцать завершивших уровни пользователей всего; рейтинг ограничен десятью строками |

Граничные учётные записи:

| Email | Логин | Пароль |
|---|---|---|
| `boundary.min@example.com` | `abc` — 3 символа | `123456` — 6 символов |
| `boundary.max@example.com` | 30 символов: `abcdefghijklmnopqrstuvwxyz1234` | 128 символов `A` |

Повторный запуск `seed` обновляет только эти тестовые записи и не удаляет
пользователей, созданных во время прогона. Чтобы пересоздать тестовые записи,
достаточно снова выполнить:

```powershell
docker compose run --rm seed
```

Команда `docker compose down -v` удалит и тестовую БД, и настройки pgAdmin.

"""Create and populate the dedicated My Angry Pony test database.

The command is safe to run repeatedly: it never drops the database or tables and
only upserts the deterministic test fixtures used by the manual test suite.
"""

from __future__ import annotations

import os
import re
from datetime import UTC, datetime, timedelta

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg2://pony:pony@localhost:5432/my_angry_pony_test",
)

NORMAL_PASSWORD = "TestPass123!"
BOUNDARY_MAX_LOGIN = "abcdefghijklmnopqrstuvwxyz1234"
BOUNDARY_MAX_PASSWORD = "A" * 128

TEST_USERS = [
    {
        "email": "player.a@example.com",
        "login": "seed_player_a",
        "password": NORMAL_PASSWORD,
        "avatar": "assets/ponies/twilight.webp",
        "progress": [(1, 400, True), (2, 720, True), (3, 0, False)],
    },
    {
        "email": "player.b@example.com",
        "login": "seed_player_b",
        "password": NORMAL_PASSWORD,
        "avatar": "assets/ponies/rainbow.webp",
        "progress": [(1, 350, True), (3, 900, True)],
    },
    {
        "email": "player.c@example.com",
        "login": "seed_player_c",
        "password": NORMAL_PASSWORD,
        "avatar": "assets/ponies/pinkie.webp",
        "progress": [(1, 130, False)],
    },
    {
        "email": "boundary.min@example.com",
        "login": "abc",
        "password": "123456",
        "avatar": "assets/ponies/applejack.webp",
        "progress": [],
    },
    {
        "email": "boundary.max@example.com",
        "login": BOUNDARY_MAX_LOGIN,
        "password": BOUNDARY_MAX_PASSWORD,
        "avatar": "assets/ponies/rarity.webp",
        "progress": [],
    },
]

# Twelve completed users are needed to demonstrate the top-10 leaderboard
# boundary. Scores are best-score values for completed levels.
LEADER_PROGRESS = [
    [(1, 500, True), (2, 900, True), (3, 1200, True)],
    [(1, 450, True), (2, 800, True), (3, 1050, True)],
    [(1, 400, True), (2, 720, True), (3, 900, True)],
    [(1, 350, True), (2, 650, True), (3, 800, True)],
    [(1, 300, True), (2, 500, True), (3, 700, True)],
    [(1, 500, True), (2, 480, True)],
    [(1, 420, True), (2, 400, True)],
    [(1, 300, True), (2, 400, True)],
    [(2, 610, True)],
    [(3, 520, True)],
]

for number, progress in enumerate(LEADER_PROGRESS, start=1):
    TEST_USERS.append(
        {
            "email": f"leader{number:02d}@example.com",
            "login": f"seed_leader_{number:02d}",
            "password": NORMAL_PASSWORD,
            "avatar": f"assets/ponies/{['twilight', 'rainbow', 'pinkie', 'applejack', 'rarity', 'fluttershy'][(number - 1) % 6]}.webp",
            "progress": progress,
        }
    )


def ensure_database() -> None:
    """Create the configured database through the server's postgres DB."""

    url = make_url(DATABASE_URL)
    database = url.database
    if not database or not re.fullmatch(r"[A-Za-z0-9_]+", database):
        raise RuntimeError("DATABASE_URL must contain a safe, explicit database name")

    admin_engine = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    try:
        with admin_engine.connect() as connection:
            exists = connection.execute(
                text("SELECT 1 FROM pg_database WHERE datname = :name"),
                {"name": database},
            ).scalar()
            if not exists:
                quoted_database = connection.dialect.identifier_preparer.quote(database)
                connection.exec_driver_sql(f"CREATE DATABASE {quoted_database}")
    finally:
        admin_engine.dispose()


def upsert_user(db, definition):
    from .auth import hash_password
    from .models import User

    user = (
        db.query(User)
        .filter((User.email == definition["email"]) | (User.login == definition["login"]))
        .one_or_none()
    )
    if user is None:
        user = User(email=definition["email"], login=definition["login"])
        db.add(user)

    user.email = definition["email"]
    user.login = definition["login"]
    user.password_hash = hash_password(definition["password"])
    user.avatar_url = definition["avatar"]
    db.flush()
    return user


def upsert_progress(db, user, entries) -> None:
    from .models import Progress

    for level_id, best_score, completed in entries:
        row = db.query(Progress).filter_by(user_id=user.id, level_id=level_id).one_or_none()
        if row is None:
            row = Progress(user_id=user.id, level_id=level_id)
            db.add(row)
        row.best_score = best_score
        row.completed = completed
    db.flush()


def upsert_seed_session(db, user, marker: str, *, revoked: bool) -> None:
    from .auth import token_hash
    from .models import AuthSession

    marker_hash = token_hash(marker)
    now = datetime.now(UTC)
    row = db.query(AuthSession).filter(AuthSession.refresh_token_hash == marker_hash).one_or_none()
    if row is None:
        row = AuthSession(user_id=user.id, refresh_token_hash=marker_hash)
        db.add(row)
    row.user_id = user.id
    row.expires_at = now + timedelta(days=7) if not revoked else now - timedelta(days=1)
    row.revoked_at = now if revoked else None
    row.game_state = None
    db.flush()


def seed() -> None:
    ensure_database()

    # Imports are delayed until the database exists.
    from .db import SessionLocal, create_tables
    from .models import AuthSession, Progress, User  # noqa: F401

    create_tables()
    with SessionLocal() as db:
        users = {}
        for definition in TEST_USERS:
            user = upsert_user(db, definition)
            upsert_progress(db, user, definition["progress"])
            users[definition["login"]] = user

        # These rows are for screenshots and SQL checks, not for token reuse.
        upsert_seed_session(
            db,
            users["seed_player_a"],
            "seed-active-session-a-v1",
            revoked=False,
        )
        upsert_seed_session(
            db,
            users["seed_player_a"],
            "seed-revoked-session-a-v1",
            revoked=True,
        )
        db.commit()

        users_count = db.query(User).count()
        progress_count = db.query(Progress).count()
        sessions_count = db.query(AuthSession).count()

    print(
        f"Test database ready: users={users_count}, "
        f"progress={progress_count}, sessions={sessions_count}"
    )


if __name__ == "__main__":
    seed()

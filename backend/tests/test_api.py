from __future__ import annotations

from backend.app.db import SessionLocal
from backend.app.models import Progress, User
from backend.tests.helpers import PASSWORD, login, register, token_headers


def test_register_success(client):
    response = register(client, "Player.Upper@Example.com", "player_upper")

    assert response.status_code == 201
    user = response.json()["user"]
    assert user["email"] == "player.upper@example.com"
    assert user["login"] == "player_upper"
    assert user["avatarUrl"] == "assets/ponies/twilight.webp"
    assert "password" not in user
    assert "password_hash" not in user

    with SessionLocal() as db:
        row = db.query(User).filter_by(email="player.upper@example.com").one()
        assert row.password_hash != PASSWORD
        assert row.password_hash.startswith("$2")

    # Regression for BUG-01: length is checked only after trimming.
    for index, invalid_login in enumerate((" a ", "ab", "   ")):
        rejected = register(
            client,
            f"short.login.{index}@example.com",
            invalid_login,
        )
        assert rejected.status_code == 422

    with SessionLocal() as db:
        assert db.query(User).count() == 1


def test_register_duplicate(client):
    first = register(client, "duplicate@example.com", "duplicate_login")
    assert first.status_code == 201

    same_email = register(client, "duplicate@example.com", "another_login")
    same_login = register(client, "another@example.com", "duplicate_login")

    assert same_email.status_code == 409
    assert same_login.status_code == 409
    with SessionLocal() as db:
        assert db.query(User).count() == 1


def test_login_invalid(client):
    assert register(client, "login.invalid@example.com", "login_invalid").status_code == 201

    wrong_password = login(client, "login.invalid@example.com", "wrong-password")
    unknown_email = login(client, "unknown@example.com")

    assert wrong_password.status_code == 401
    assert unknown_email.status_code == 401
    assert "accessToken" not in wrong_password.json()
    assert "refreshToken" not in wrong_password.json()
    assert "accessToken" not in unknown_email.json()


def test_protected_without_token(client):
    calls = [
        ("get", "/api/profile", {}),
        ("get", "/api/progress", {}),
        ("get", "/api/game/state?levelId=1", {}),
        ("post", "/api/game/start", {"json": {"levelId": 1}}),
        (
            "post",
            "/api/shot",
            {"json": {"levelId": 1, "ponyId": "twilight", "angle": 45, "power": 50}},
        ),
        ("post", "/api/auth/logout", {}),
    ]

    for method, path, kwargs in calls:
        response = getattr(client, method)(path, **kwargs)
        assert response.status_code == 401, f"{method.upper()} {path}"


def test_refresh_rotation_and_reuse(client):
    assert register(client, "refresh@example.com", "refresh_user").status_code == 201
    tokens = login(client, "refresh@example.com").json()

    refreshed = client.post(
        "/api/auth/refresh",
        json={"refreshToken": tokens["refreshToken"]},
    )
    assert refreshed.status_code == 200
    new_tokens = refreshed.json()
    assert new_tokens["refreshToken"] != tokens["refreshToken"]

    reused = client.post(
        "/api/auth/refresh",
        json={"refreshToken": tokens["refreshToken"]},
    )
    old_access = client.get(
        "/api/profile",
        headers=token_headers(tokens["accessToken"]),
    )
    new_access = client.get(
        "/api/profile",
        headers=token_headers(new_tokens["accessToken"]),
    )

    assert reused.status_code == 401
    assert old_access.status_code == 401
    assert new_access.status_code == 200


def test_logout_revokes_session(client):
    assert register(client, "logout@example.com", "logout_user").status_code == 201
    tokens = login(client, "logout@example.com").json()
    headers = token_headers(tokens["accessToken"])

    assert client.post("/api/auth/logout", headers=headers).status_code == 204
    assert client.get("/api/profile", headers=headers).status_code == 401
    assert (
        client.post(
            "/api/auth/refresh",
            json={"refreshToken": tokens["refreshToken"]},
        ).status_code
        == 401
    )


def test_best_score_not_downgraded(client):
    assert register(client, "record@example.com", "record_user").status_code == 201
    token = login(client, "record@example.com").json()["accessToken"]
    headers = token_headers(token)

    def start_level_one():
        response = client.post("/api/game/start", headers=headers, json={"levelId": 1})
        assert response.status_code == 200

    def shot(pony: str, angle: int, power: int):
        response = client.post(
            "/api/shot",
            headers=headers,
            json={
                "levelId": 1,
                "ponyId": pony,
                "angle": angle,
                "power": power,
            },
        )
        assert response.status_code == 200
        return response.json()

    # Three kills in two shots: 200 + 100 points and a 100-point bonus.
    start_level_one()
    assert shot("rainbow", 53, 68)["gameState"]["score"] == 200
    best = shot("twilight", 39, 100)
    assert best["won"] is True
    assert best["gameState"]["score"] == 400

    # Three kills in three shots: 300 points plus only a 50-point bonus.
    start_level_one()
    assert shot("rainbow", 54, 67)["gameState"]["score"] == 100
    assert shot("rainbow", 31, 100)["gameState"]["score"] == 200
    worse = shot("twilight", 39, 100)
    assert worse["won"] is True
    assert worse["gameState"]["score"] == 350

    progress = client.get("/api/progress", headers=headers)
    assert progress.status_code == 200
    assert progress.json() == [
        {"levelId": 1, "bestScore": 400, "completed": True}
    ]
    with SessionLocal() as db:
        rows = db.query(Progress).filter_by(level_id=1).all()
        assert len(rows) == 1
        assert rows[0].best_score == 400

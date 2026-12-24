from __future__ import annotations

PASSWORD = "TestPass123!"


def register(client, email: str, login: str):
    return client.post(
        "/api/auth/register",
        json={"email": email, "login": login, "password": PASSWORD},
    )


def login(client, email: str, password: str = PASSWORD):
    return client.post(
        "/api/auth/login",
        json={"email": email, "password": password},
    )


def token_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}

import hashlib
import os
from datetime import UTC, datetime, timedelta
from typing import Annotated

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .db import get_db
from .models import AuthSession, User

SECRET_KEY = os.getenv("SECRET_KEY", "").strip()
_INSECURE_SECRETS = {
    "change-me-in-production",
    "change-this-secret-in-production",
    "replace-with-at-least-32-random-characters",
}
if len(SECRET_KEY) < 32 or SECRET_KEY in _INSECURE_SECRETS:
    raise RuntimeError(
        "SECRET_KEY must be set to a unique random value of at least 32 characters"
    )
ALGORITHM = "HS256"
bearer = HTTPBearer(auto_error=False)
CredentialsDep = Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]
DbDep = Annotated[Session, Depends(get_db)]


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, password_hash: str) -> bool:
    return bcrypt.checkpw(password.encode(), password_hash.encode())


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def make_token(user_id: int, session_id: int, token_type: str, minutes: int) -> str:
    now = datetime.now(UTC)
    payload = {"sub": str(user_id), "sid": session_id, "typ": token_type, "iat": now, "exp": now + timedelta(minutes=minutes)}
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def decode_token(token: str, expected_type: str) -> dict:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except jwt.PyJWTError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Недействительный токен") from exc
    if payload.get("typ") != expected_type:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Неверный тип токена")
    return payload


def session_expiry() -> datetime:
    return datetime.now(UTC) + timedelta(days=7)


def create_session(db: Session, user: User) -> tuple[str, str, AuthSession]:
    row = AuthSession(user_id=user.id, refresh_token_hash="pending", expires_at=session_expiry())
    db.add(row)
    db.flush()
    access = make_token(user.id, row.id, "access", 15)
    refresh = make_token(user.id, row.id, "refresh", 7 * 24 * 60)
    row.refresh_token_hash = token_hash(refresh)
    return access, refresh, row


def current_context(
    credentials: CredentialsDep,
    db: DbDep,
) -> tuple[User, AuthSession]:
    if not credentials:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Нужно войти")
    payload = decode_token(credentials.credentials, "access")
    row = db.get(AuthSession, int(payload["sid"]))
    user = db.get(User, int(payload["sub"]))
    if not row or not user or row.revoked_at is not None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Сессия завершена")
    return user, row


ContextDep = Annotated[tuple[User, AuthSession], Depends(current_context)]


def current_user(context: ContextDep) -> User:
    return context[0]

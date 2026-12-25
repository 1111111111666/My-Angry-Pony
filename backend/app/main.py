from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import game_logic
from .auth import (
    create_session,
    current_context,
    current_user,
    decode_token,
    hash_password,
    token_hash,
    verify_password,
)
from .db import create_tables, get_db
from .level_data import LEVELS, get_level
from .models import AuthSession, Progress, User
from .schemas import LoginIn, ProfileIn, RefreshIn, RegisterIn, ShotIn, StartGameIn

DbSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(current_user)]
CurrentContext = Annotated[tuple[User, AuthSession], Depends(current_context)]
LevelIdQuery = Annotated[int, Query(alias="levelId")]


@asynccontextmanager
async def lifespan(_: FastAPI):
    create_tables()
    yield


app = FastAPI(
    title="My Angry Pony API",
    description="REST API браузерной игры My Angry Pony: аккаунты, сессии, уровни, выстрелы, прогресс и рейтинг.",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(GZipMiddleware, minimum_size=500)


@app.middleware("http")
async def cache_headers(request, call_next):
    response = await call_next(request)
    path = request.url.path

    if path.startswith("/api/") or path == "/openapi.json":
        response.headers["Cache-Control"] = "no-store"
    elif path == "/" or path.endswith(".html"):
        # Revalidate HTML so a new asset version is discovered after deploy.
        response.headers["Cache-Control"] = "no-cache"
    elif path.startswith("/js/") or path.startswith("/css/"):
        # JS/CSS URLs contain a version query string.
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    elif path.startswith("/assets/"):
        response.headers["Cache-Control"] = "public, max-age=2592000"

    return response


def public_user(user: User) -> dict:
    return {"id": user.id, "email": user.email, "login": user.login, "avatarUrl": user.avatar_url}


def token_response(access: str, refresh: str) -> dict:
    return {"accessToken": access, "refreshToken": refresh}


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.post("/api/auth/register", status_code=status.HTTP_201_CREATED)
def register(data: RegisterIn, db: DbSession):
    user = User(
        email=data.email.strip().lower(),
        login=data.login.strip(),
        password_hash=hash_password(data.password),
        avatar_url="assets/ponies/twilight.webp",
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Email или логин уже заняты") from exc
    db.refresh(user)
    return {"user": public_user(user)}


@app.post("/api/auth/login")
def login(data: LoginIn, db: DbSession):
    user = db.query(User).filter(func.lower(User.email) == data.email.strip().lower()).first()
    if not user or not verify_password(data.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Неверный email или пароль")
    access, refresh, _ = create_session(db, user)
    db.commit()
    return token_response(access, refresh)


@app.post("/api/auth/refresh")
def refresh(data: RefreshIn, db: DbSession):
    payload = decode_token(data.refreshToken, "refresh")
    row = db.get(AuthSession, int(payload["sid"]))
    now = datetime.now(UTC)
    if not row or row.revoked_at is not None or row.expires_at <= now or row.refresh_token_hash != token_hash(data.refreshToken):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Refresh-токен недействителен")
    user = db.get(User, row.user_id)
    if not user:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Пользователь не найден")
    row.revoked_at = now
    access, refresh_token, _ = create_session(db, user)
    db.commit()
    return token_response(access, refresh_token)


@app.post("/api/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(context: CurrentContext, db: DbSession):
    _, row = context
    row.revoked_at = datetime.now(UTC)
    db.commit()


@app.get("/api/profile")
def get_profile(user: CurrentUser):
    return public_user(user)


@app.put("/api/profile")
def update_profile(data: ProfileIn, user: CurrentUser, db: DbSession):
    if data.login is not None:
        user.login = data.login.strip()
    if data.email is not None:
        user.email = data.email.strip().lower()
    if data.avatarUrl is not None:
        user.avatar_url = data.avatarUrl
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Email или логин уже заняты") from exc
    db.refresh(user)
    return public_user(user)


@app.get("/api/levels")
def levels():
    return [
        {"id": level["id"], "name": level["name"], "maxShots": level["maxShots"], "allowedPonies": level["allowedPonies"]}
        for level in LEVELS
    ]


@app.get("/api/levels/{level_id}")
def level(level_id: int):
    item = get_level(level_id)
    if not item:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Уровень не найден")
    return item


@app.get("/api/game/state")
def get_game_state(level_id: LevelIdQuery, context: CurrentContext, db: DbSession):
    item = get_level(level_id)
    if not item:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Уровень не найден")
    _, auth_session = context
    state = auth_session.game_state
    if not state or state.get("levelId") != level_id:
        state = game_logic.new_state(item)
        auth_session.game_state = state
        db.commit()
    return {"gameState": state}


@app.post("/api/game/start")
def start_game(data: StartGameIn, context: CurrentContext, db: DbSession):
    item = get_level(data.levelId)
    if not item:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Уровень не найден")
    _, auth_session = context
    auth_session.game_state = game_logic.new_state(item)
    db.commit()
    return {"gameState": auth_session.game_state}


@app.post("/api/shot")
def shot(data: ShotIn, context: CurrentContext, db: DbSession):
    item = get_level(data.levelId)
    if not item:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Уровень не найден")
    user, auth_session = context
    state = dict(auth_session.game_state or game_logic.new_state(item))
    try:
        result = game_logic.apply_shot(state, item, data.ponyId, data.angle, data.power)
    except ValueError as exc:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={
                "detail": str(exc),
                "gameState": auth_session.game_state,
            },
        )
    auth_session.game_state = state
    if result["won"]:
        progress = db.query(Progress).filter_by(user_id=user.id, level_id=item["id"]).first()
        if not progress:
            progress = Progress(user_id=user.id, level_id=item["id"], best_score=0, completed=False)
            db.add(progress)
        progress.best_score = max(progress.best_score, state["score"])
        progress.completed = True
    db.commit()
    return result


@app.get("/api/progress")
def progress(user: CurrentUser, db: DbSession):
    rows = db.query(Progress).filter_by(user_id=user.id).order_by(Progress.level_id).all()
    return [{"levelId": row.level_id, "bestScore": row.best_score, "completed": row.completed} for row in rows]


@app.get("/api/leaderboard")
def leaderboard(db: DbSession):
    rows = (
        db.query(User, func.sum(Progress.best_score).label("total"))
        .join(Progress, Progress.user_id == User.id)
        .filter(Progress.completed.is_(True))
        .group_by(User.id)
        .order_by(func.sum(Progress.best_score).desc())
        .limit(10)
        .all()
    )
    return [{"login": user.login, "avatarUrl": user.avatar_url, "total": int(total or 0)} for user, total in rows]


frontend_dir = Path(__file__).resolve().parents[2] / "frontend"
if frontend_dir.exists():
    app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="frontend")

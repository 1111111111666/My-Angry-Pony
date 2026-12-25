from pydantic import BaseModel, EmailStr, Field, field_validator


def trim_login(value):
    """Normalize a login before Pydantic checks its length."""

    return value.strip() if isinstance(value, str) else value


class RegisterIn(BaseModel):
    email: EmailStr
    login: str = Field(min_length=3, max_length=30)
    password: str = Field(min_length=6, max_length=128)

    _normalize_login = field_validator("login", mode="before")(trim_login)


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class RefreshIn(BaseModel):
    refreshToken: str


class ProfileIn(BaseModel):
    login: str | None = Field(default=None, min_length=3, max_length=30)
    email: EmailStr | None = None
    avatarUrl: str | None = Field(default=None, max_length=255)

    _normalize_login = field_validator("login", mode="before")(trim_login)


class StartGameIn(BaseModel):
    levelId: int


class ShotIn(BaseModel):
    levelId: int
    ponyId: str
    angle: float
    power: float

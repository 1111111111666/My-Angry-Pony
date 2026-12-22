from pydantic import BaseModel, EmailStr, Field


class RegisterIn(BaseModel):
    email: EmailStr
    login: str = Field(min_length=3, max_length=30)
    password: str = Field(min_length=6, max_length=128)


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class RefreshIn(BaseModel):
    refreshToken: str


class ProfileIn(BaseModel):
    login: str | None = Field(default=None, min_length=3, max_length=30)
    email: EmailStr | None = None
    avatarUrl: str | None = Field(default=None, max_length=255)


class StartGameIn(BaseModel):
    levelId: int


class ShotIn(BaseModel):
    levelId: int
    ponyId: str
    angle: float
    power: float

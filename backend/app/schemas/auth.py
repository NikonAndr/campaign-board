from typing import Annotated

from pydantic import BaseModel, EmailStr, Field, StringConstraints

UserName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class RegisterIn(BaseModel):
    name: UserName
    email: EmailStr = Field(max_length=255)
    password: str = Field(min_length=8, max_length=72)


class UserOut(BaseModel):
    id: int
    name: str
    email: str
    role: str | None = None


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"

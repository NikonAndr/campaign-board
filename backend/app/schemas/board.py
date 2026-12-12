from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

# Przycina białe znaki z końców i wymaga 1..100 znaków (odpowiednik CHECK length(trim(name)) > 0)
BoardName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=100),
]


class BoardCreate(BaseModel):
    name: BoardName
    description: str | None = None


class BoardUpdate(BaseModel):
    name: BoardName | None = None
    description: str | None = None


class BoardOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None = None
    archived_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
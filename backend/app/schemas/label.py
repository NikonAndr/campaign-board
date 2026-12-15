from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

LabelName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]


class LabelCreate(BaseModel):
    name: LabelName
    color: str = Field(default="#888888", pattern=r"^#[0-9a-fA-F]{6}$")


class TaskLabelAdd(BaseModel):
    label_id: int

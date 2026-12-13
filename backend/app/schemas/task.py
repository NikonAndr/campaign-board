from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

TaskStatus = Literal["todo", "in_progress", "review", "done"]
TaskPriority = Literal["low", "medium", "high"]

# Przycina spacje na końcach i pilnuje 1..200 znaków (odpowiednik CHECK length(trim(title)) > 0)
TaskTitle = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=200),
]


class AssigneeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


class LabelOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    color: str


class CommentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    author_id: int
    author_name: str
    content: str
    created_at: datetime
    updated_at: datetime


class TaskCreate(BaseModel):
    title: TaskTitle
    description: str | None = None
    status: TaskStatus = "todo"
    priority: TaskPriority = "medium"
    due_date: date | None = None
    assignee_ids: list[int] = Field(default_factory=list)
    label_ids: list[int] = Field(default_factory=list)


class TaskUpdate(BaseModel):
    title: TaskTitle | None = None
    description: str | None = None
    priority: TaskPriority | None = None
    due_date: date | None = None


class TaskStatusUpdate(BaseModel):
    status: TaskStatus

class TaskAssigneeAdd(BaseModel):
    user_id: int

class TaskCardOut(BaseModel):
    """Lekki model pojedynczej karty zadania wyświetlanej w kolumnie tablicy."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    board_id: int
    title: str
    status: TaskStatus
    priority: TaskPriority
    due_date: date | None = None
    is_overdue: bool = False
    assignees: list[AssigneeOut] = Field(default_factory=list)
    labels: list[LabelOut] = Field(default_factory=list)


class TaskDetailOut(TaskCardOut):
    """Pełny model szczegółów zadania (po otwarciu karty)."""

    board_name: str | None = None
    description: str | None = None
    archived_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    comments: list[CommentOut] = Field(default_factory=list)


class ArchivedTaskOut(BaseModel):
    """Model zarchiwizowanego zadania na liście GET /archive."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    board_id: int
    board_name: str
    title: str
    status: TaskStatus
    priority: TaskPriority
    due_date: date | None = None
    archived_at: datetime
    assignees: list[AssigneeOut] = Field(default_factory=list)
    labels: list[LabelOut] = Field(default_factory=list)
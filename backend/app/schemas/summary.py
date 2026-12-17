from datetime import date

from pydantic import BaseModel


class BoardSummaryOut(BaseModel):
    board_id: int
    name: str
    todo: int
    in_progress: int
    review: int
    done: int
    overdue: int


class WorkloadOut(BaseModel):
    user_id: int
    name: str
    task_count: int
    overdue: int


class OverdueOut(BaseModel):
    id: int
    name: str
    overdue: int
    oldest_due_date: date

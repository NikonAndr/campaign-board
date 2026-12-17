from fastapi import APIRouter, Depends, HTTPException, status
from psycopg import Connection

from app.db import get_conn
from app.routers.tasks import _check_task_editable
from app.schemas.comment import CommentCreate
from app.schemas.task import CommentOut
from app.security import current_member

router = APIRouter(prefix="/tasks/{task_id}/comments", tags=["comments"])

COMMENTS_SQL = """
    SELECT c.id, c.author_id, u.name AS author_name, c.content, c.created_at, c.updated_at
    FROM comments c
    JOIN users u ON u.id = c.author_id
    WHERE c.task_id = %s AND c.is_active
"""


@router.get("", response_model=list[CommentOut], summary="Komentarze zadania (T.13)")
def list_comments(task_id: int, conn: Connection = Depends(get_conn)) -> list[dict]:
    task = conn.execute(
        """
        SELECT t.id
        FROM tasks t
        JOIN boards b ON b.id = t.board_id
        WHERE t.id = %s AND t.is_active AND b.is_active
        """,
        (task_id,),
    ).fetchone()
    if task is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Nie znaleziono zadania")

    return conn.execute(COMMENTS_SQL + " ORDER BY c.created_at, c.id", (task_id,)).fetchall()


@router.post(
    "",
    response_model=CommentOut,
    status_code=status.HTTP_201_CREATED,
    summary="Dodanie komentarza do zadania (T.13)",
)
def add_comment(
    task_id: int,
    payload: CommentCreate,
    user: dict = Depends(current_member),
    conn: Connection = Depends(get_conn),
) -> dict:
    _check_task_editable(conn, task_id)

    comment = conn.execute(
        "INSERT INTO comments (task_id, author_id, content) VALUES (%s, %s, %s) RETURNING id",
        (task_id, user["id"], payload.content),
    ).fetchone()
    return conn.execute(COMMENTS_SQL + " AND c.id = %s", (task_id, comment["id"])).fetchone()

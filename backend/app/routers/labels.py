from fastapi import APIRouter, Depends, HTTPException, Response, status
from psycopg import Connection, errors

from app.db import get_conn
from app.routers.tasks import _check_task_editable, _fetch_task_detail
from app.schemas.label import LabelCreate, TaskLabelAdd
from app.schemas.task import LabelOut, TaskDetailOut

router = APIRouter(tags=["labels"])


@router.get("/labels", response_model=list[LabelOut], summary="Lista etykiet (T.12)")
def list_labels(conn: Connection = Depends(get_conn)) -> list[dict]:
    return conn.execute(
        "SELECT id, name, color FROM labels WHERE is_active ORDER BY name"
    ).fetchall()


@router.post(
    "/labels",
    response_model=LabelOut,
    status_code=status.HTTP_201_CREATED,
    summary="Dodanie etykiety (T.12)",
)
def create_label(payload: LabelCreate, conn: Connection = Depends(get_conn)) -> dict:
    try:
        return conn.execute(
            "INSERT INTO labels (name, color) VALUES (%s, %s) RETURNING id, name, color",
            (payload.name, payload.color),
        ).fetchone()
    except errors.UniqueViolation:
        raise HTTPException(status.HTTP_409_CONFLICT, "Etykieta o takiej nazwie już istnieje")


@router.post(
    "/tasks/{task_id}/labels",
    response_model=TaskDetailOut,
    status_code=status.HTTP_201_CREATED,
    summary="Przypisanie etykiety do zadania (T.12)",
)
def add_task_label(
    task_id: int,
    payload: TaskLabelAdd,
    conn: Connection = Depends(get_conn),
) -> dict:
    _check_task_editable(conn, task_id)

    label = conn.execute(
        "SELECT id FROM labels WHERE id = %s AND is_active", (payload.label_id,)
    ).fetchone()
    if label is None:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, "Etykieta nie istnieje lub jest nieaktywna"
        )

    try:
        conn.execute(
            "INSERT INTO task_labels (task_id, label_id) VALUES (%s, %s)",
            (task_id, payload.label_id),
        )
    except errors.UniqueViolation:
        raise HTTPException(status.HTTP_409_CONFLICT, "Etykieta jest już przypisana do zadania")

    return _fetch_task_detail(conn, task_id)


@router.delete(
    "/tasks/{task_id}/labels/{label_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Odpięcie etykiety od zadania (T.12)",
)
def remove_task_label(
    task_id: int,
    label_id: int,
    conn: Connection = Depends(get_conn),
) -> Response:
    _check_task_editable(conn, task_id)

    deleted = conn.execute(
        "DELETE FROM task_labels WHERE task_id = %s AND label_id = %s",
        (task_id, label_id),
    ).rowcount
    if deleted == 0:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Etykieta nie jest przypisana do zadania")

    return Response(status_code=status.HTTP_204_NO_CONTENT)

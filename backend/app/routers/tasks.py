from fastapi import APIRouter, Depends, HTTPException, Response, status
from psycopg import Connection, errors

from app.db import get_conn
from app.schemas.task import (
    TaskAssigneeAdd,
    TaskDetailOut,
    TaskStatusUpdate,
    TaskUpdate,
)

router = APIRouter(prefix="/tasks", tags=["tasks"])


def _fetch_task_detail(conn: Connection, task_id: int) -> dict:
    """Pobiera pełne szczegóły aktywnego zadania wraz z nazwą tablicy, wykonawcami, etykietami i komentarzami."""
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT
                t.id,
                t.board_id,
                b.name AS board_name,
                t.title,
                t.description,
                t.status,
                t.priority,
                t.due_date,
                t.archived_at,
                t.created_at,
                t.updated_at,
                (t.due_date IS NOT NULL AND t.due_date < CURRENT_DATE AND t.status <> 'done') AS is_overdue
            FROM tasks t
            JOIN boards b ON b.id = t.board_id
            WHERE t.id = %s
              AND t.is_active = TRUE
              AND b.is_active = TRUE
            """,
            (task_id,),
        )
        task_row = cur.fetchone()
        if task_row is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Nie znaleziono zadania",
            )

        # Wykonawcy zadania (users + assignments)
        cur.execute(
            """
            SELECT u.id, u.name
            FROM assignments a
            JOIN users u ON u.id = a.user_id
            WHERE a.task_id = %s
              AND u.is_active = TRUE
            ORDER BY u.id ASC
            """,
            (task_id,),
        )
        assignees = cur.fetchall()

        # Aktywne etykiety przypisane do zadania
        cur.execute(
            """
            SELECT l.id, l.name, l.color
            FROM task_labels tl
            JOIN labels l ON l.id = tl.label_id
            WHERE tl.task_id = %s
              AND l.is_active = TRUE
            ORDER BY l.id ASC
            """,
            (task_id,),
        )
        labels = cur.fetchall()

        # Aktywne komentarze w kolejności chronologicznej
        cur.execute(
            """
            SELECT
                c.id,
                c.author_id,
                u.name AS author_name,
                c.content,
                c.created_at,
                c.updated_at
            FROM comments c
            JOIN users u ON u.id = c.author_id
            WHERE c.task_id = %s
              AND c.is_active = TRUE
            ORDER BY c.created_at ASC, c.id ASC
            """,
            (task_id,),
        )
        comments = cur.fetchall()

    return {
        **task_row,
        "assignees": assignees,
        "labels": labels,
        "comments": comments,
    }


def _check_task_editable(conn: Connection, task_id: int) -> None:
    """Sprawdza, czy zadanie istnieje i nie znajduje się w archiwum (404 / 409)."""
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT
                t.id,
                t.archived_at AS task_archived_at,
                b.archived_at AS board_archived_at
            FROM tasks t
            JOIN boards b ON b.id = t.board_id
            WHERE t.id = %s
              AND t.is_active = TRUE
              AND b.is_active = TRUE
            """,
            (task_id,),
        )
        row = cur.fetchone()

    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Nie znaleziono zadania",
        )

    if row["task_archived_at"] is not None or row["board_archived_at"] is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Nie można modyfikować zarchiwizowanego zadania ani zadania na zarchiwizowanej tablicy",
        )


@router.get(
    "/{task_id}",
    response_model=TaskDetailOut,
    summary="Szczegóły zadania wraz z nazwą tablicy, wykonawcami, etykietami i komentarzami",
)
def get_task_detail(
    task_id: int,
    conn: Connection = Depends(get_conn),
) -> dict:
    return _fetch_task_detail(conn, task_id)


@router.patch(
    "/{task_id}",
    response_model=TaskDetailOut,
    summary="Edycja szczegółów zadania (tytuł, opis, priorytet, termin)",
)
def update_task(
    task_id: int,
    payload: TaskUpdate,
    conn: Connection = Depends(get_conn),
) -> dict:
    _check_task_editable(conn, task_id)

    updates = payload.model_dump(exclude_unset=True)
    if not updates:
        return _fetch_task_detail(conn, task_id)

    set_clauses = [f"{col} = %s" for col in updates]
    values = [*updates.values(), task_id]

    with conn.cursor() as cur:
        cur.execute(
            f"""
            UPDATE tasks
            SET {", ".join(set_clauses)}
            WHERE id = %s
              AND is_active = TRUE
              AND archived_at IS NULL
            """,
            values,
        )
        if cur.rowcount == 0:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Nie znaleziono zadania",
            )

    conn.commit()
    return _fetch_task_detail(conn, task_id)


@router.patch(
    "/{task_id}/status",
    response_model=TaskDetailOut,
    summary="Zmiana statusu zadania (dowolne przejście między kolumnami zgodnie z RB.01)",
)
def update_task_status(
    task_id: int,
    payload: TaskStatusUpdate,
    conn: Connection = Depends(get_conn),
) -> dict:
    _check_task_editable(conn, task_id)

    with conn.cursor() as cur:
        cur.execute(
            """
            UPDATE tasks
            SET status = %s
            WHERE id = %s
              AND is_active = TRUE
              AND archived_at IS NULL
            """,
            (payload.status, task_id),
        )
        if cur.rowcount == 0:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Nie znaleziono zadania",
            )

    conn.commit()
    return _fetch_task_detail(conn, task_id)


@router.delete(
    "/{task_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Usunięcie zadania (soft delete: is_active = FALSE)",
)
def delete_task(
    task_id: int,
    conn: Connection = Depends(get_conn),
) -> Response:
    with conn.cursor() as cur:
        cur.execute(
            """
            UPDATE tasks
            SET is_active = FALSE
            WHERE id = %s
              AND is_active = TRUE
            """,
            (task_id,),
        )
        if cur.rowcount == 0:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Nie znaleziono zadania",
            )

    conn.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)

@router.post(
    "/{task_id}/assignees",
    response_model=TaskDetailOut,
    status_code=status.HTTP_201_CREATED,
    summary="Przypisanie aktywnego członka zespołu do zadania",
)
def add_task_assignee(
    task_id: int,
    payload: TaskAssigneeAdd,
    conn: Connection = Depends(get_conn),
) -> dict:
    _check_task_editable(conn, task_id)

    with conn.cursor() as cur:
        # 1. Sprawdzenie, czy user istnieje i jest aktywnym członkiem zespołu (spoza zespołu -> 422)
        cur.execute(
            """
            SELECT u.id
            FROM team_members tm
            JOIN users u ON u.id = tm.user_id
            WHERE tm.user_id = %s
              AND tm.is_active = TRUE
              AND u.is_active = TRUE
            """,
            (payload.user_id,),
        )
        if cur.fetchone() is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Użytkownik nie istnieje lub nie jest aktywnym członkiem zespołu",
            )

        # 2. Próba przypisania (duplikat PRIMARY KEY (task_id, user_id) -> 409)
        try:
            cur.execute(
                """
                INSERT INTO assignments (task_id, user_id)
                VALUES (%s, %s)
                """,
                (task_id, payload.user_id),
            )
        except errors.UniqueViolation:
            conn.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Użytkownik jest już przypisany do tego zadania",
            )

    conn.commit()
    return _fetch_task_detail(conn, task_id)


@router.delete(
    "/{task_id}/assignees/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Odpięcie wykonawcy od zadania",
)
def remove_task_assignee(
    task_id: int,
    user_id: int,
    conn: Connection = Depends(get_conn),
) -> Response:
    _check_task_editable(conn, task_id)

    with conn.cursor() as cur:
        cur.execute(
            """
            DELETE FROM assignments
            WHERE task_id = %s
              AND user_id = %s
            """,
            (task_id, user_id),
        )
        if cur.rowcount == 0:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Użytkownik nie jest przypisany do tego zadania",
            )

    conn.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)

@router.post(
    "/{task_id}/archive",
    response_model=TaskDetailOut,
    summary="Archiwizacja ukończonego zadania (procedura archive_task)",
)
def archive_task(
    task_id: int,
    conn: Connection = Depends(get_conn),
) -> dict:
    with conn.cursor() as cur:
        # 1. Sprawdzenie, czy zadanie w ogóle istnieje (brak -> 404)
        cur.execute(
            """
            SELECT t.id
            FROM tasks t
            WHERE t.id = %s AND t.is_active = TRUE
            """,
            (task_id,),
        )
        if cur.fetchone() is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Zadanie nie istnieje",
            )

        # 2. Wywołanie procedury bazodanowej RB.03 (status != 'done' lub już zarchiwizowane -> 409 z komunikatem z procedury)
        try:
            cur.execute("CALL archive_task(%s)", (task_id,))
        except errors.RaiseException as exc:
            conn.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=exc.diag.message_primary or "Zarchiwizować można tylko aktywne zadanie w statusie Gotowe",
            )

    conn.commit()
    return _fetch_task_detail(conn, task_id)
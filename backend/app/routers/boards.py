from fastapi import APIRouter, Depends, HTTPException, Query, status
from psycopg import Connection, errors

from app.db import get_conn
from app.schemas.board import BoardCreate, BoardOut, BoardUpdate
from app.schemas.task import TaskCardOut, TaskPriority

router = APIRouter(prefix="/boards", tags=["boards"])


@router.get(
    "",
    response_model=list[BoardOut],
    summary="Lista wszystkich tablic (aktywne najpierw, potem zarchiwizowane)",
)
def list_boards(conn: Connection = Depends(get_conn)) -> list[dict]:
    rows = conn.execute(
        """
        SELECT id, name, description, archived_at, created_at, updated_at
        FROM boards
        WHERE is_active = TRUE
        ORDER BY (archived_at IS NOT NULL) ASC, created_at DESC
        """
    ).fetchall()
    return rows


@router.post(
    "",
    response_model=BoardOut,
    status_code=status.HTTP_201_CREATED,
    summary="Tworzy nową tablicę",
)
def create_board(
    payload: BoardCreate,
    conn: Connection = Depends(get_conn),
) -> dict:
    try:
        row = conn.execute(
            """
            INSERT INTO boards (name, description)
            VALUES (%s, %s)
            RETURNING id, name, description, archived_at, created_at, updated_at
            """,
            (payload.name, payload.description),
        ).fetchone()
    except errors.UniqueViolation:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Tablica o takiej nazwie już istnieje",
        )
    return row


@router.patch(
    "/{board_id}",
    response_model=BoardOut,
    summary="Aktualizuje nazwę lub opis tablicy",
)
def update_board(
    board_id: int,
    payload: BoardUpdate,
    conn: Connection = Depends(get_conn),
) -> dict:
    updates = payload.model_dump(exclude_unset=True)

    # Jeśli użytkownik nie przesłał żadnych pól do zmiany, zwracamy aktualny stan tablicy
    if not updates:
        row = conn.execute(
            """
            SELECT id, name, description, archived_at, created_at, updated_at
            FROM boards
            WHERE id = %s AND is_active = TRUE
            """,
            (board_id,),
        ).fetchone()
        if row is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Nie znaleziono tablicy",
            )
        return row

    set_clauses = [f"{col} = %s" for col in updates]
    values = [*updates.values(), board_id]

    try:
        row = conn.execute(
            f"""
            UPDATE boards
            SET {", ".join(set_clauses)}
            WHERE id = %s AND is_active = TRUE
            RETURNING id, name, description, archived_at, created_at, updated_at
            """,
            values,
        ).fetchone()
    except errors.UniqueViolation:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Tablica o takiej nazwie już istnieje",
        )

    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Nie znaleziono tablicy",
        )
    return row


@router.post(
    "/{board_id}/archive",
    response_model=BoardOut,
    summary="Archiwizuje tablicę",
)
def archive_board(
    board_id: int,
    conn: Connection = Depends(get_conn),
) -> dict:
    existing = conn.execute(
        """
        SELECT id, archived_at
        FROM boards
        WHERE id = %s AND is_active = TRUE
        """,
        (board_id,),
    ).fetchone()

    if existing is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Nie znaleziono tablicy",
        )

    if existing["archived_at"] is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Tablica jest już zarchiwizowana",
        )

    row = conn.execute(
        """
        UPDATE boards
        SET archived_at = now()
        WHERE id = %s AND is_active = TRUE
        RETURNING id, name, description, archived_at, created_at, updated_at
        """,
        (board_id,),
    ).fetchone()
    return row

@router.get(
    "/{board_id}/tasks",
    response_model=list[TaskCardOut],
    summary="Widok tablicy: lista aktywnych zadań z opcjonalnymi filtrami",
)
def get_board_tasks(
    board_id: int,
    priority: TaskPriority | None = Query(default=None),
    assignee_id: int | None = Query(default=None),
    label_id: int | None = Query(default=None),
    only_overdue: bool = Query(default=False),
    conn=Depends(get_conn),
):
    with conn.cursor() as cur:
        cur.execute(
            "SELECT id FROM boards WHERE id = %s AND is_active",
            (board_id,),
        )
        if cur.fetchone() is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Nie znaleziono tablicy",
            )

        conditions = ["t.board_id = %s"]
        params: list = [board_id]

        if priority is not None:
            conditions.append("t.priority = %s")
            params.append(priority)

        if assignee_id is not None:
            conditions.append(
                """
                EXISTS (
                    SELECT 1
                    FROM assignments a_filter
                    JOIN users u_filter ON u_filter.id = a_filter.user_id
                    WHERE a_filter.task_id = t.id
                      AND a_filter.user_id = %s
                      AND u_filter.is_active
                )
                """
            )
            params.append(assignee_id)

        if label_id is not None:
            conditions.append(
                """
                EXISTS (
                    SELECT 1
                    FROM task_labels tl_filter
                    JOIN labels l_filter ON l_filter.id = tl_filter.label_id
                    WHERE tl_filter.task_id = t.id
                      AND tl_filter.label_id = %s
                      AND l_filter.is_active
                )
                """
            )
            params.append(label_id)

        if only_overdue:
            conditions.append("t.is_overdue = TRUE")

        where_clause = " AND ".join(conditions)

        query = f"""
            SELECT
                t.id,
                t.board_id,
                t.title,
                t.status,
                t.priority,
                t.due_date,
                t.is_overdue,
                COALESCE(
                    array_agg(DISTINCT jsonb_build_object('id', u.id, 'name', u.name))
                    FILTER (WHERE u.id IS NOT NULL),
                    '{{}}'
                ) AS assignees,
                COALESCE(
                    array_agg(DISTINCT jsonb_build_object('id', l.id, 'name', l.name, 'color', l.color))
                    FILTER (WHERE l.id IS NOT NULL),
                    '{{}}'
                ) AS labels
            FROM v_active_tasks t
            LEFT JOIN assignments a ON a.task_id = t.id
            LEFT JOIN users u ON u.id = a.user_id AND u.is_active
            LEFT JOIN task_labels tl ON tl.task_id = t.id
            LEFT JOIN labels l ON l.id = tl.label_id AND l.is_active
            WHERE {where_clause}
            GROUP BY
                t.id,
                t.board_id,
                t.title,
                t.status,
                t.priority,
                t.due_date,
                t.is_overdue,
                t.created_at
            ORDER BY t.created_at ASC, t.id ASC
        """

        cur.execute(query, params)
        rows = cur.fetchall()

    return rows
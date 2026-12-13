from fastapi import APIRouter, Depends, HTTPException, Query, status
from psycopg import Connection, errors

from app.db import get_conn
from app.schemas.board import BoardCreate, BoardOut, BoardUpdate
from app.schemas.task import TaskCardOut, TaskCreate, TaskDetailOut, TaskPriority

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


@router.post(
    "/{board_id}/tasks",
    response_model=TaskDetailOut,
    status_code=status.HTTP_201_CREATED,
    summary="Tworzy nowe zadanie z wykonawcami i etykietami w jednej transakcji",
)
def create_board_task(
    board_id: int,
    payload: TaskCreate,
    conn: Connection = Depends(get_conn),
) -> dict:
    # Usuwamy ewentualne duplikaty ID przy zachowaniu kolejności
    assignee_ids = list(dict.fromkeys(payload.assignee_ids))
    label_ids = list(dict.fromkeys(payload.label_ids))

    try:
        with conn.transaction():
            with conn.cursor() as cur:
                # 1. Sprawdzenie tablicy (usunięta -> 404, zarchiwizowana -> 409)
                cur.execute(
                    """
                    SELECT id, name, archived_at
                    FROM boards
                    WHERE id = %s AND is_active = TRUE
                    """,
                    (board_id,),
                )
                board = cur.fetchone()
                if board is None:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail="Nie znaleziono tablicy",
                    )
                if board["archived_at"] is not None:
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail="Nie można dodać zadania do zarchiwizowanej tablicy",
                    )

                # 2. INSERT nowego zadania — RB.01: status zawsze 'todo'
                cur.execute(
                    """
                    INSERT INTO tasks (board_id, title, description, status, priority, due_date)
                    VALUES (%s, %s, %s, 'todo', %s, %s)
                    RETURNING id, board_id, title, description, status, priority,
                              due_date, archived_at, created_at, updated_at,
                              COALESCE(due_date < CURRENT_DATE, FALSE) AS is_overdue
                    """,
                    (
                        board_id,
                        payload.title,
                        payload.description,
                        payload.priority,
                        payload.due_date,
                    ),
                )
                task_row = cur.fetchone()
                task_id = task_row["id"]

                # 3. INSERT wykonawców (muszą istnieć, być aktywni i należeć do zespołu)
                assignees = []
                if assignee_ids:
                    cur.execute(
                        """
                        WITH inserted AS (
                            INSERT INTO assignments (task_id, user_id)
                            SELECT %s, u.id
                            FROM team_members tm
                            JOIN users u ON u.id = tm.user_id
                            WHERE tm.user_id = ANY(%s)
                              AND tm.is_active = TRUE
                              AND u.is_active = TRUE
                            RETURNING user_id
                        )
                        SELECT u.id, u.name
                        FROM inserted i
                        JOIN users u ON u.id = i.user_id
                        ORDER BY u.id
                        """,
                        (task_id, assignee_ids),
                    )
                    assignees = cur.fetchall()
                    if len(assignees) != len(assignee_ids):
                        raise HTTPException(
                            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                            detail="Co najmniej jeden wykonawca nie istnieje lub nie należy do zespołu",
                        )

                # 4. INSERT etykiet (muszą istnieć i być aktywne)
                labels = []
                if label_ids:
                    cur.execute(
                        """
                        WITH inserted AS (
                            INSERT INTO task_labels (task_id, label_id)
                            SELECT %s, l.id
                            FROM labels l
                            WHERE l.id = ANY(%s)
                              AND l.is_active = TRUE
                            RETURNING label_id
                        )
                        SELECT l.id, l.name, l.color
                        FROM inserted i
                        JOIN labels l ON l.id = i.label_id
                        ORDER BY l.id
                        """,
                        (task_id, label_ids),
                    )
                    labels = cur.fetchall()
                    if len(labels) != len(label_ids):
                        raise HTTPException(
                            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                            detail="Co najmniej jedna etykieta nie istnieje lub jest nieaktywna",
                        )

                return {
                    **task_row,
                    "board_name": board["name"],
                    "assignees": assignees,
                    "labels": labels,
                    "comments": [],
                }
    except HTTPException:
        # Context manager `with conn.transaction():` automatycznie wykonuje ROLLBACK
        # przy każdym wyjątku (w tym HTTPException) i puszcza go dalej do FastAPI.
        raise
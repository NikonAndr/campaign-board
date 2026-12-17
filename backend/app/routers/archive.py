from fastapi import APIRouter, Depends, Query
from psycopg import Connection
from psycopg.rows import dict_row

from app.db import get_conn
from app.schemas.task import ArchivedTaskOut

router = APIRouter(prefix="/archive", tags=["archive"])


@router.get(
    "",
    response_model=list[ArchivedTaskOut],
    summary="Lista zarchiwizowanych zadań (najnowsze najpierw)",
)
def list_archived_tasks(
    include_archived_boards: bool = Query(
        default=False,
        description="Czy dołączać zadania z zarchiwizowanych tablic",
    ),
    conn: Connection = Depends(get_conn),
) -> list[dict]:
    board_filter = "" if include_archived_boards else "AND b.archived_at IS NULL"

    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            f"""
            SELECT
                t.id,
                t.board_id,
                b.name AS board_name,
                t.title,
                t.status,
                t.priority,
                t.due_date,
                t.archived_at
            FROM tasks t
            JOIN boards b ON b.id = t.board_id
            WHERE t.is_active = TRUE
              AND b.is_active = TRUE
              AND t.archived_at IS NOT NULL
              {board_filter}
            ORDER BY t.archived_at DESC, t.id DESC
            """
        )
        tasks = cur.fetchall()

        if not tasks:
            return []

        task_ids = [row["id"] for row in tasks]

        # Pobranie wykonawców dla zarchiwizowanych zadań
        cur.execute(
            """
            SELECT a.task_id, u.id, u.name
            FROM assignments a
            JOIN users u ON u.id = a.user_id
            WHERE a.task_id = ANY(%s)
            ORDER BY u.name
            """,
            (task_ids,),
        )
        assignees_by_task: dict[int, list[dict]] = {tid: [] for tid in task_ids}
        for row in cur.fetchall():
            assignees_by_task[row["task_id"]].append(
                {"id": row["id"], "name": row["name"]}
            )

        # Pobranie etykiet dla zarchiwizowanych zadań
        cur.execute(
            """
            SELECT tl.task_id, l.id, l.name, l.color
            FROM task_labels tl
            JOIN labels l ON l.id = tl.label_id
            WHERE tl.task_id = ANY(%s)
              AND l.is_active = TRUE
            ORDER BY l.name
            """,
            (task_ids,),
        )
        labels_by_task: dict[int, list[dict]] = {tid: [] for tid in task_ids}
        for row in cur.fetchall():
            labels_by_task[row["task_id"]].append(
                {"id": row["id"], "name": row["name"], "color": row["color"]}
            )

    for task in tasks:
        task["assignees"] = assignees_by_task[task["id"]]
        task["labels"] = labels_by_task[task["id"]]

    return tasks
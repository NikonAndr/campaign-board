from fastapi import APIRouter, Depends, Query
from psycopg import Connection

from app.db import get_conn
from app.schemas.summary import BoardSummaryOut, OverdueOut, WorkloadOut

router = APIRouter(prefix="/summary", tags=["summary"])


@router.get("/boards", response_model=list[BoardSummaryOut], summary="Postęp tablic (T.15)")
def board_summary(conn: Connection = Depends(get_conn)) -> list[dict]:
    return conn.execute("SELECT * FROM v_board_summary ORDER BY name").fetchall()


@router.get("/workload", response_model=list[WorkloadOut], summary="Obciążenie osób (T.15)")
def workload(conn: Connection = Depends(get_conn)) -> list[dict]:
    return conn.execute("SELECT * FROM v_workload ORDER BY task_count DESC, name").fetchall()


@router.get(
    "/overdue",
    response_model=list[OverdueOut],
    summary="Osoby z co najmniej `threshold` zaległymi zadaniami (T.16)",
)
def overdue(
    threshold: int = Query(default=1, ge=1),
    conn: Connection = Depends(get_conn),
) -> list[dict]:
    return conn.execute(
        """
        SELECT u.id, u.name, COUNT(*) AS overdue, MIN(t.due_date) AS oldest_due_date
        FROM v_active_tasks t
        JOIN assignments a ON a.task_id = t.id
        JOIN users u       ON u.id = a.user_id
        WHERE t.is_overdue
        GROUP BY u.id, u.name
        HAVING COUNT(*) >= %s
        ORDER BY overdue DESC, u.name
        """,
        (threshold,),
    ).fetchall()

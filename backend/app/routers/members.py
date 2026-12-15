from fastapi import APIRouter, Depends, Response, status
from psycopg import Connection

from app.db import get_conn
from app.schemas.member import MemberAdd, MemberOut
from app.security import require_admin

router = APIRouter(prefix="/members", tags=["members"])

MEMBERS_SQL = """
    SELECT u.id, u.name, u.email, m.role, m.created_at AS member_since
    FROM team_members m
    JOIN users u ON u.id = m.user_id
    WHERE m.is_active
"""


@router.get("", response_model=list[MemberOut], summary="Lista członków zespołu (T.04)")
def list_members(conn: Connection = Depends(get_conn)) -> list[dict]:
    return conn.execute(MEMBERS_SQL + " ORDER BY u.name").fetchall()


@router.post(
    "",
    response_model=MemberOut,
    status_code=status.HTTP_201_CREATED,
    summary="Dodanie członka zespołu po e-mailu, tylko admin (T.03)",
)
def add_member(
    payload: MemberAdd,
    admin: dict = Depends(require_admin),
    conn: Connection = Depends(get_conn),
) -> dict:
    conn.execute("CALL add_member(%s, %s)", (admin["id"], payload.email))
    return conn.execute(MEMBERS_SQL + " AND u.email = lower(%s)", (payload.email,)).fetchone()


@router.delete(
    "/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Usunięcie członka zespołu, tylko admin (T.05)",
)
def remove_member(
    user_id: int,
    admin: dict = Depends(require_admin),
    conn: Connection = Depends(get_conn),
) -> Response:
    conn.execute("CALL remove_member(%s, %s)", (admin["id"], user_id))
    return Response(status_code=status.HTTP_204_NO_CONTENT)

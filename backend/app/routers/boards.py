from fastapi import APIRouter, Depends, HTTPException, status
from psycopg import Connection, errors

from app.db import get_conn
from app.schemas import BoardCreate, BoardOut, BoardUpdate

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
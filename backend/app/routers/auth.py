from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from psycopg import Connection, errors

from app.db import get_conn
from app.schemas.auth import RegisterIn, TokenOut, UserOut
from app.security import create_token, current_user, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/register",
    response_model=UserOut,
    status_code=status.HTTP_201_CREATED,
    summary="Rejestracja konta (T.01)",
)
def register(payload: RegisterIn, conn: Connection = Depends(get_conn)) -> dict:
    try:
        return conn.execute(
            """
            INSERT INTO users (name, email, password_hash)
            VALUES (%s, lower(%s), %s)
            RETURNING id, name, email
            """,
            (payload.name, payload.email, hash_password(payload.password)),
        ).fetchone()
    except errors.UniqueViolation:
        raise HTTPException(status.HTTP_409_CONFLICT, "Konto o takim adresie e-mail już istnieje")


@router.post("/login", response_model=TokenOut, summary="Logowanie, zwraca token (T.02)")
def login(
    form: OAuth2PasswordRequestForm = Depends(),
    conn: Connection = Depends(get_conn),
) -> dict:
    user = conn.execute(
        """
        SELECT u.id, u.name, u.password_hash, m.role
        FROM users u
        LEFT JOIN team_members m ON m.user_id = u.id AND m.is_active
        WHERE u.email = lower(%s) AND u.is_active
        """,
        (form.username,),
    ).fetchone()
    if user is None or not verify_password(form.password, user["password_hash"]):
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Nieprawidłowy e-mail lub hasło",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return {"access_token": create_token(user["id"])}


@router.get("/me", response_model=UserOut, summary="Zalogowany użytkownik i jego rola")
def me(user: dict = Depends(current_user)) -> dict:
    return user

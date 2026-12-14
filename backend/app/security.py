from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from psycopg import Connection

from app.config import JWT_SECRET
from app.db import get_conn

TOKEN_HOURS = 8

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login", auto_error=False)


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, password_hash: str) -> bool:
    return bcrypt.checkpw(password.encode(), password_hash.encode())


def create_token(user_id: int) -> str:
    expires = datetime.now(timezone.utc) + timedelta(hours=TOKEN_HOURS)
    return jwt.encode({"sub": str(user_id), "exp": expires}, JWT_SECRET, algorithm="HS256")


def unauthorized() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Brak logowania lub token wygasł",
        headers={"WWW-Authenticate": "Bearer"},
    )


def current_user(
    token: str | None = Depends(oauth2_scheme),
    conn: Connection = Depends(get_conn),
) -> dict:
    if token is None:
        raise unauthorized()
    try:
        user_id = int(jwt.decode(token, JWT_SECRET, algorithms=["HS256"])["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise unauthorized()

    # T.02: to samo zapytanie co przy logowaniu, ale po id z tokena
    user = conn.execute(
        """
        SELECT u.id, u.name, u.email, m.role
        FROM users u
        LEFT JOIN team_members m ON m.user_id = u.id AND m.is_active
        WHERE u.id = %s AND u.is_active
        """,
        (user_id,),
    ).fetchone()
    if user is None:
        raise unauthorized()
    return user


def current_member(user: dict = Depends(current_user)) -> dict:
    if user["role"] is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Nie należysz do zespołu")
    return user


def require_admin(user: dict = Depends(current_member)) -> dict:
    if user["role"] != "admin":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Wymagane uprawnienia administratora")
    return user

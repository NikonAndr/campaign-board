from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from psycopg import Connection

from app.db import get_conn, pool
from app.errors import register_error_handlers
from app.routers import archive, auth, boards, comments, labels, members, summary, tasks
from app.security import current_member


@asynccontextmanager
async def lifespan(app: FastAPI):
    pool.open()
    yield
    pool.close()


app = FastAPI(
    title="campaign-board API",
    description=(
        "Backend aplikacji do zarządzania zadaniami zespołu marketingu. "
        "Projekt na kurs Bazy danych, etap 3."
    ),
    version="0.1.0",
    lifespan=lifespan,
)
register_error_handlers(app)
app.include_router(auth.router)
app.include_router(members.router, dependencies=[Depends(current_member)])
app.include_router(boards.router, dependencies=[Depends(current_member)])
app.include_router(tasks.router, dependencies=[Depends(current_member)])
app.include_router(labels.router, dependencies=[Depends(current_member)])
app.include_router(comments.router, dependencies=[Depends(current_member)])
app.include_router(summary.router, dependencies=[Depends(current_member)])
app.include_router(archive.router, dependencies=[Depends(current_member)])


@app.get("/health", tags=["system"], summary="Sprawdza, czy backend i baza działają")
def health(conn: Connection = Depends(get_conn)) -> dict:
    conn.execute("SELECT 1")
    return {"status": "ok", "database": "ok"}
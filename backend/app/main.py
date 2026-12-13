from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from psycopg import Connection

from app.db import get_conn, pool
from app.routers import archive, boards, tasks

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
app.include_router(boards.router)
app.include_router(tasks.router)
app.include_router(archive.router)
@app.get("/health", tags=["system"], summary="Sprawdza, czy backend i baza działają")
def health(conn: Connection = Depends(get_conn)) -> dict:
    conn.execute("SELECT 1")
    return {"status": "ok", "database": "ok"}



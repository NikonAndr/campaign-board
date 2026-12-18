# campaign-board

A web app for managing the tasks of a small online shop's marketing team, modelled on a simplified Trello. Each campaign (e.g. Black Friday) is a board with four columns: To do, In progress, In review and Done. Tasks have a priority, a due date, assignees, labels and comments, and a summary view shows campaign progress and each person's workload. Built for the Databases course at Wrocław University of Science and Technology (2026/27) with PostgreSQL and a FastAPI backend (a React frontend comes in stage 4).

## Running locally

Requirements: Docker and Python 3.12 (or [uv](https://docs.astral.sh/uv/), which fetches Python for you).

**1. Configuration**

```bash
cp .env.example .env
```

If port 5432 is already taken on your machine, set `POSTGRES_PORT=5433` in `.env` and use the same port in `DATABASE_URL`.

**2. Database**

```bash
docker compose up -d
```

On first start PostgreSQL runs every file in `sql/` (`schema.sql`, then `seed.sql`). After changing them, recreate the database with `docker compose down -v && docker compose up -d`.

**3. Backend**

```bash
cd backend
uv venv --python 3.12        # or: python3.12 -m venv .venv
source .venv/bin/activate
uv pip install -r requirements.txt   # or: pip install -r requirements.txt
uvicorn app.main:app --reload
```

The API docs (Swagger UI) are at http://127.0.0.1:8000/docs. `GET /health` returns `200` when the backend can reach the database.

### Test accounts (`sql/seed.sql`)

All seeded accounts use the password: **`Haslo123!`**

* **Admin:** `admin@campaign.pl`
* **Team members:** `hanna@campaign.pl`, `andrzej@campaign.pl`
* **Removed team member:** `marek@campaign.pl`
* **User outside the team:** `kasia@campaign.pl`

### Logging in with Swagger

Click **Authorize** and enter an account's e-mail in the `username` field and its password in `password` (leave `client_id` and `client_secret` empty). Swagger then sends the token with every request. Everything except `/auth/*` and `/health` requires team membership; adding and removing members requires the admin role.

## API overview

| Area | Endpoints |
|---|---|
| Accounts | `POST /auth/register`, `POST /auth/login`, `GET /auth/me` |
| Team members | `GET /members`, `POST /members` (admin), `DELETE /members/{user_id}` (admin) |
| Boards | `GET/POST /boards`, `PATCH /boards/{id}`, `POST /boards/{id}/archive`, `GET/POST /boards/{id}/tasks` |
| Tasks | `GET/PATCH/DELETE /tasks/{id}`, `PATCH /tasks/{id}/status`, `POST /tasks/{id}/archive`, `POST /tasks/{id}/assignees`, `DELETE /tasks/{id}/assignees/{user_id}` |
| Labels and comments | `GET/POST /labels`, `POST /tasks/{id}/labels`, `DELETE /tasks/{id}/labels/{label_id}`, `GET/POST /tasks/{id}/comments` |
| Archive and summaries | `GET /archive`, `GET /summary/boards`, `GET /summary/workload`, `GET /summary/overdue` |

Errors are returned as `{"detail": "..."}` with status 401, 403, 404, 409 or 422.

## Project structure

```
sql/schema.sql           tables, views, procedures, triggers
sql/seed.sql             test data
backend/app/main.py      application, routers, /health
backend/app/routers/     endpoints and SQL queries
backend/app/schemas/     Pydantic models (validation and responses)
backend/app/security.py  passwords (bcrypt), JWT tokens, roles
backend/app/errors.py    database and validation errors mapped to HTTP codes
```

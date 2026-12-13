# campaign-board

A web app for managing the tasks of a small online shop's marketing team, modelled on a simplified Trello. Each campaign (e.g. Black Friday) is a board with four columns: To do, In progress, In review and Done. Tasks have a priority, a due date, assignees, labels and comments, and a summary view shows campaign progress and each person's workload. Built for the Databases course at Wrocław University of Science and Technology (2026/27) with PostgreSQL, a FastAPI backend and a React frontend.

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

## Dokumentacja etapu 3 — uwagi implementacyjne

- **Widok tablicy z filtrami (`GET /boards/{board_id}/tasks`)**: wymagania `T.07` (wyświetlenie zadań na tablicy) oraz `T.08` (filtrowanie po priorytecie, wykonawcy, etykiecie i zaległościach) zostały połączone w jeden wspólny endpoint korzystający z widoku `v_active_tasks` oraz agregacji `array_agg`.

- **Dodawanie zadania z wykonawcami i etykietami (`POST /boards/{board_id}/tasks`)**: wymaganie `T.09` zrealizowano w jednej transakcji wielotabelowej (`tasks`, `assignments`, `task_labels`) z automatycznym wycofaniem zmian (`ROLLBACK`) oraz kodem `422` w przypadku nieistniejącego lub nieaktywnego wykonawcy/etykiety. Zgodnie z regułą biznesową `RB.01` nowe zadanie zawsze otrzymuje początkowy status `todo`, a dodanie zadania do nieistniejącej lub zarchiwizowanej tablicy zwraca odpowiednio `404` lub `409`.

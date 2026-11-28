# Spendly API

The HTTP API uses FastAPI, SQLAlchemy 2, Psycopg, and PostgreSQL hosted on Neon.
Alembic applies schema changes; the API does not create tables at startup.

## Setup

From `backend/`, create and activate a virtual environment if needed, install
dependencies, and create `.env` from `.env.example` only if you do not already
have a local `.env`:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

Set `DATABASE_URL` in `.env` to your Neon pooled PostgreSQL connection URL. The
API accepts standard `postgresql://` URLs and uses Psycopg 3. Include
`sslmode=require`. Use a direct Neon connection URL for migrations. Keep `.env`
private; `.env.example` contains placeholders, not credentials.

## Migrations

The initial migration is `migrations/versions/0001_create_transactions.py`.
Apply it with:

```powershell
alembic upgrade head
```

For Neon, set the direct connection URL only for the migration command (replace
the placeholder locally; do not commit the URL):

```powershell
$env:DATABASE_URL = "<your Neon direct PostgreSQL URL>"
.\.venv\Scripts\alembic.exe upgrade head
Remove-Item Env:DATABASE_URL
```

Create and apply future schema changes with:

```powershell
alembic revision --autogenerate -m "describe the schema change"
alembic upgrade head
```

Review generated migrations before applying them.

## Run the API

```powershell
python -m uvicorn app.main:app --reload --port 8000
```

API docs are at <http://localhost:8000/docs>. Health check:

```powershell
Invoke-RestMethod http://localhost:8000/api/health
```

## Endpoints

| Method | Path | Behavior |
| --- | --- | --- |
| GET | `/api/transactions` | List transactions; supports `offset`, `limit`, `date`, `type`, and `category` |
| GET | `/api/transactions/{id}` | Fetch one transaction |
| POST | `/api/transactions` | Create a transaction; returns 201 |
| PUT | `/api/transactions/{id}` | Replace a transaction |
| DELETE | `/api/transactions/{id}` | Delete a transaction; returns 204 |
| GET | `/api/transactions/summary` | Income, expenses, balance, and transaction count; optional `date` scopes totals to one day |
| GET | `/api/health` | API and database health |

Money is stored as PostgreSQL `NUMERIC(12, 2)` and serialized as JSON decimal
strings to preserve precision. Create/update bodies use `title`, `amount`,
`type` (`income` or `expense`), `category`, and ISO `date`; responses also
include `id`, `createdAt`, and `updatedAt`. Amounts must be positive and have at
most two decimal places. Text is trimmed and bounded, and unknown fields are
rejected.

Invalid input returns 422, missing transactions return 404, successful create
returns 201, successful delete returns 204, and database failures return 503.
Errors share the `{ "error": { "code", "message", "details" } }` shape.

## Tests

Tests use an isolated in-memory SQLite database and do not write to Neon:

```powershell
python -m pytest
```

Run one test module with:

```powershell
python -m pytest tests/test_transactions.py -v
```

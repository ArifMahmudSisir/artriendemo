# Atelier AI — custom suit designer

Customer journey from the Dec 15, 2026 meeting: register/sign in → garment (sport jacket /
two-piece / three-piece) → fabric (collection or upload your own) → details (lapel, fastening,
button finish, trousers/jeans for sport jackets) → your photo → AI previews ($1 per generation,
4 variations) → order (generation charges credited back). Every customer's uploads, generations
and orders are private to their account. Includes an admin panel: stats, fabric collection,
option toggles, prompt templates and pricing.

Data lives in PostgreSQL and photo/fabric uploads live on a Docker volume, so both survive a
restart. The AI step is simulated: the backend builds the real prompt it would send to OpenAI
(`gpt-image-1`), waits a configurable delay, and the frontend draws illustrated previews.

## Run

```bash
cp .env.example .env
# edit .env: set ADMIN_EMAIL and ADMIN_PASSWORD (8+ chars) to bootstrap an admin account.
# There is no default admin — without these two vars, no admin user is created.
docker compose up -d --build
```

Open http://localhost:15001 (admin at http://localhost:15001/#/admin, sign in with the
`ADMIN_EMAIL`/`ADMIN_PASSWORD` you set). Set `FRONTEND_PORT` in `.env` to use a different host
port.
Stop with `docker compose down` (add `-v` to also wipe the database and uploads volumes).

### Configuration (`.env`)

See `.env.example` for the full list. Notable vars:

- `POSTGRES_PASSWORD` — Postgres password for the `atelier` user/database. The backend's
  connection string is built from this automatically
  (`postgresql+psycopg://atelier:${POSTGRES_PASSWORD}@db:5432/atelier`), so normally this is the
  only thing you need to set.
- `DATABASE_URL` — optional override for the backend's connection string, only needed if you're
  pointing the backend at a different or external Postgres instance. Setting it in `.env`
  overrides the backend container's connection string directly (Compose substitutes it in at
  parse time) and takes precedence over `POSTGRES_PASSWORD`. Leave it unset unless you need it.
- `ADMIN_EMAIL` / `ADMIN_PASSWORD` — the only way to get an admin account; leave both unset to
  skip admin bootstrap.
- `COOKIE_SECURE` — set to `true` once the site is served over HTTPS.
- `AI_MOCK_DELAY_SECONDS` — how long the simulated AI generation step takes.

`.env` is gitignored; never commit it. Only `.env.example` (with placeholder values) is tracked.

## Stack

- `backend/` — Python 3.12, FastAPI, PostgreSQL (via SQLAlchemy + Alembic). All endpoints under
  `/api`. Private uploads (customer photos, custom fabrics) are stored on disk under
  `UPLOAD_DIR` (`/data/uploads` in the container, backed by the `uploads` volume) and served
  back only to their owner.
- `frontend/` — React 18 + Vite, served by nginx, which proxies `/api` to the backend.

## Local development (without Docker)

```bash
cd backend && python -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000      # Swagger UI at http://localhost:8000/docs
cd frontend && npm install && npm run dev       # http://localhost:5173
```

## Testing

Backend test suite (spins up its own `atelier_test` database, migrates and seeds it, and tears
the schema down between tests). On a fresh clone, first copy `.env.example` to `.env` (even
without editing it, Compose needs it to resolve `POSTGRES_PASSWORD` consistently across runs):

```bash
cp .env.example .env
docker compose -f docker-compose.yml -f docker-compose.test.yml run --rm --build backend-test pytest
```

Browser smoke test (registers an account, designs a suit, generates AI previews and places an
order against a running stack):

```bash
docker compose up -d --build
cd frontend && npm run smoke       # needs google-chrome; BASE_URL defaults to http://localhost:15001
```

## Going to production with real AI

Replace the simulated step in `create_generation` (`backend/app/routers/customer.py`) with a
call to the OpenAI Images edit endpoint, passing the customer photo and fabric image plus the
prompt from `build_prompt`. Prompt templates and price per generation are already editable in
the admin panel.

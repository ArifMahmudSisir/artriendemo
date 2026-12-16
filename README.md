# Atelier AI — custom suit designer (prototype)

Clickable prototype of the customer journey from the Dec 15, 2026 meeting:
garment (sport jacket / two-piece / three-piece) → fabric (collection or upload your own) →
details (lapel, fastening, button finish, trousers/jeans for sport jackets) → your photo →
AI previews ($1 per generation, 4 variations) → order (generation charges credited back).
Includes an admin panel: stats, fabric collection, option toggles, prompt templates and pricing.

**All data is fake and in memory.** It resets when the backend restarts.
The AI step is simulated: the backend builds the real prompt it would send to OpenAI
(`gpt-image-1`), waits ~2 s, and the frontend draws illustrated previews.

## Run

```bash
docker compose up -d --build
```

Open http://localhost:8080 (admin at http://localhost:8080/#/admin).
Stop with `docker compose down`.

## Stack

- `backend/` — Python 3.12, FastAPI. All endpoints under `/api`.
- `frontend/` — React 18 + Vite, served by nginx, which proxies `/api` to the backend.

## Local development (without Docker)

```bash
cd backend && python -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000      # Swagger UI at http://localhost:8000/docs
cd frontend && npm install && npm run dev       # http://localhost:5173
```

## Going to production with real AI

Replace the simulated step in `create_generation` (`backend/app/main.py`) with a call to the
OpenAI Images edit endpoint, passing the customer photo and fabric image plus the prompt from
`build_prompt`. Prompt templates and price per generation are already editable in the admin panel.

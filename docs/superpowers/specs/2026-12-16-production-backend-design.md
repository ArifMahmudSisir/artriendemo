# Production backend — design

Source: client meeting summary (Dec 15, 2026) and the working prototype in this repo.
Scope: replace the prototype's in-memory fake state with a real backend. Out of scope
(separate plans): real OpenAI image generation, real payments for the $1 charge,
mobile apps and store publishing.

## Goals

1. All data persists across restarts: catalog, options, prompt templates, settings,
   users, photos, generations, orders.
2. Customers have accounts. Browsing the catalog is public; uploading, generating
   and ordering require login.
3. Admin side (catalog, options, prompts, pricing, stats) requires an admin account.
4. Each customer sees and is credited only their own photos, fabrics, generations
   and orders.
5. Uploaded photos are private to their owner.

## Decisions

- **Database:** PostgreSQL 16, SQLAlchemy 2.0 ORM, Alembic migrations.
- **Money:** integer cents everywhere in the DB and API. API fields end in `_cents`.
  The frontend formats cents for display.
- **Auth:** email + password, Argon2id hashes (`argon2-cffi`). Server-side sessions:
  a random token (`secrets.token_urlsafe(32)`) in an httpOnly cookie named
  `atelier_session`, SameSite=Lax, `Secure` when `COOKIE_SECURE=true`. Only the
  SHA-256 of the token is stored. Sessions last 30 days. Logout deletes the session.
- **Roles:** `users.is_admin` boolean. The first admin comes from `ADMIN_EMAIL` and
  `ADMIN_PASSWORD` env vars at seed time. There is no default admin password.
- **Uploads:** files live on a Docker volume at `UPLOAD_DIR` (default `/data/uploads`).
  They are served only through authenticated endpoints that check ownership, never
  as a public static directory. The file content must decode as JPEG, PNG or WEBP
  (checked with Pillow), max 8 MB.
- **Seed:** `backend/app/data.py` remains the seed source. Seeding is idempotent and
  runs on every container start after migrations. It drops the prototype's
  `FAKE_HISTORY`: stats come from real rows only.
- **AI step:** stays simulated (same prompt building, same 4 scenes), with the delay
  configurable via `AI_MOCK_DELAY_SECONDS` (default 1.8, tests use 0).
- **Credit:** at order time, if `credit_on_purchase` is on, all of *that customer's*
  uncredited generations are credited to the order, at most once (row locks).
  The prototype credited everyone's generations; that is the bug this fixes.
- **Snapshots:** a generation stores its charge, prompts and scenes. An order stores
  its quote and everything needed to redraw the chosen preview (fabric, finish
  colour, trousers, category name) as JSON. Later catalog edits never change past
  orders.
- **Deleting a fabric** that any generation uses returns 409; admins hide it instead.
  A generation that references a hidden or missing fabric or option returns 422.

## API changes from the prototype

- New: `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/logout`,
  `GET /api/auth/me`.
- `GET /api/photos/{id}/file` and `GET /api/fabrics/{id}/image` replace the public
  `/api/uploads/...` mount.
- `POST /api/orders` takes `{generation_id, variation_index, fitting}`. Name and
  email come from the account. Repeating the same order returns the existing order.
- All money fields are renamed to `*_cents`.

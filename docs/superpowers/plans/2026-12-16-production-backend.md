# Production Backend Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the prototype's in-memory fake state with PostgreSQL persistence, customer and admin accounts, and private persistent uploads, without changing the customer journey.

**Architecture:** The FastAPI app in `backend/app/main.py` is split into focused modules (config, db, models, auth, storage, seed, three routers). Postgres runs as a compose service; Alembic owns the schema; an idempotent seed loads `data.py` on every start. The React frontend gains login/register, sends cookies same-origin, and formats integer cents.

**Tech Stack:** Python 3.12, FastAPI 0.115, SQLAlchemy 2.0, Alembic 1.14, psycopg 3, argon2-cffi, Pillow, pytest + FastAPI TestClient; PostgreSQL 16; React 18 + Vite; Docker Compose.

**Spec:** `docs/superpowers/specs/2026-12-16-production-backend-design.md`

## Global Constraints

- Money is integer cents in DB and API; every money field in the API ends in `_cents`.
- Session cookie: name `atelier_session`, httpOnly, `SameSite=Lax`, `Secure` iff `COOKIE_SECURE=true`, 30-day expiry; DB stores only `sha256(token)` hex.
- Passwords: Argon2id via `argon2-cffi`, minimum 8 characters. Emails stored lowercased and unique.
- Login failure message is exactly `Email or password is incorrect` for unknown email and wrong password alike (401).
- Anonymous → 401 `Log in to continue`; customer on admin route → 403 `Admin only`.
- Another user's photo, fabric, generation or order → 404, never 403 (no existence leak).
- Uploads: JPEG/PNG/WEBP verified by Pillow decoding, max 8 MB (`8 * 1024 * 1024`) → 415 / 413; stored under `UPLOAD_DIR` (default `/data/uploads`); never mounted as public static files.
- No default admin credentials. Admin is created only from `ADMIN_EMAIL` + `ADMIN_PASSWORD`.
- `AI_MOCK_DELAY_SECONDS` default `1.8`; tests set `0`.
- Remove `FAKE_HISTORY` usage: stats are computed from rows only.
- Keep all existing string ids (`f1`, `notch`, `sb2`, `two_piece`, …) so the frontend keeps working.
- Pinned versions: `fastapi==0.115.6 uvicorn[standard]==0.34.0 python-multipart==0.0.20 sqlalchemy==2.0.36 psycopg[binary]==3.2.3 alembic==1.14.0 argon2-cffi==23.1.0 pillow==11.0.0`; dev: `pytest==8.3.4 httpx==0.28.1`.

## Review Focus

1. **Double-submitted or concurrent orders** — the $1 credits must be applied once and the repeat must return the same order (Task 6: `test_repeat_order_returns_same_order`, `test_concurrent_orders_credit_once`).
2. **A non-image file renamed `.png`** must be rejected with 415, not stored (Task 4: `test_upload_rejects_fake_png`).
3. **Guessing another customer's ids** (photo, custom fabric, generation, order) must return 404 (Task 4: `test_photo_of_other_user_is_404`; Task 6: `test_other_users_generation_is_404`).
4. **Admin hides or deletes a fabric while a customer has it selected** — generate returns 422 `Fabric is no longer available`; delete of a used fabric returns 409 (Task 5: `test_delete_used_fabric_conflicts`; Task 6: `test_generate_with_hidden_fabric_is_422`).
5. **Restart** — data and uploaded photos survive `docker compose down && docker compose up -d` (Task 8, Step 3).

---

## File Structure

```
backend/
  Dockerfile                 multi-stage: runtime + test target
  entrypoint.sh              alembic upgrade head → python -m app.seed → uvicorn
  requirements.txt           runtime pins
  requirements-dev.txt       -r requirements.txt + test pins
  alembic.ini, alembic/env.py, alembic/versions/0001_initial.py
  app/
    config.py                Settings from env
    db.py                    engine, SessionLocal, Base, get_db
    models.py                all ORM models
    seed.py                  idempotent seed + `python -m app.seed`
    auth.py                  hashing, sessions, deps, /api/auth router
    storage.py               save/verify/load uploads
    prompts.py               PLACEHOLDERS, build_prompt (moved from main.py)
    routers/catalog.py       public catalog, fabric/photo upload + file routes
    routers/customer.py      generations, wallet, quote, orders
    routers/admin.py         admin fabrics/options/prompts/settings/stats
    main.py                  app assembly only
    data.py                  seed source (unchanged except FAKE_HISTORY removed)
  tests/
    conftest.py, test_schema.py, test_seed.py, test_auth.py,
    test_uploads.py, test_admin.py, test_customer_flow.py
db/init/01-test-db.sql       creates atelier_test
docker-compose.yml           + db service, volumes, env
docker-compose.test.yml      backend-test service
.env.example
frontend/src/auth.jsx        AuthProvider, useAuth
frontend/src/pages/Login.jsx
frontend/e2e/smoke.mjs       playwright-core journey
```

---

### Task 1: Database foundation and test harness

**Files:**
- Create: `backend/app/config.py`, `backend/app/db.py`, `backend/app/models.py`, `backend/alembic.ini`, `backend/alembic/env.py`, `backend/alembic/versions/0001_initial.py`, `backend/requirements-dev.txt`, `backend/tests/conftest.py`, `backend/tests/test_schema.py`, `db/init/01-test-db.sql`, `docker-compose.test.yml`
- Modify: `backend/requirements.txt`, `backend/Dockerfile`, `docker-compose.yml`, `.gitignore`

**Interfaces:**
- Produces:
  - `config.settings` with `database_url: str`, `upload_dir: Path`, `cookie_secure: bool`, `session_ttl_days: int = 30`, `ai_mock_delay_seconds: float = 1.8`, `admin_email: str | None`, `admin_password: str | None` (read from env `DATABASE_URL`, `UPLOAD_DIR`, `COOKIE_SECURE`, `AI_MOCK_DELAY_SECONDS`, `ADMIN_EMAIL`, `ADMIN_PASSWORD`).
  - `db.Base`, `db.engine`, `db.SessionLocal`, `db.get_db() -> Iterator[Session]`.
  - Models (table names in brackets), all with these columns:
    - `User` [users]: `id int pk`, `email str unique`, `name str`, `password_hash str`, `is_admin bool=False`, `created_at`.
    - `AuthSession` [auth_sessions]: `token_hash str pk`, `user_id fk users`, `expires_at datetime tz`.
    - `Category` [categories]: `id str pk`, `name`, `tagline`, `base_price_cents int`, `pieces JSON`, `position int`.
    - `Fabric` [fabrics]: `id str pk`, `name`, `mill`, `composition`, `weight`, `color str(7)`, `pattern str`, `premium_cents int`, `available bool`, `owner_id fk users nullable` (non-null = customer upload), `image_path str nullable`, `position int`.
    - `Option` [options]: pk (`group str`, `id str`), `name`, `note nullable`, `color nullable`, `kind nullable`, `enabled bool`, `position int`.
    - `PromptTemplate` [prompt_templates]: `category_id fk pk`, `template text`.
    - `Setting` [settings]: `key str pk`, `value JSON`.
    - `Photo` [photos]: `id str pk` (10 hex), `owner_id fk`, `path str`, `created_at`.
    - `Generation` [generations]: `id str pk`, `user_id fk`, `request JSON`, `photo_id fk nullable`, `fabric_id fk fabrics` (RESTRICT), `variations JSON`, `charge_cents int`, `credited_order_id str nullable`, `provider`, `model`, `created_at`.
    - `Order` [orders]: `id str pk` (`AT-1001`…), `user_id fk`, `generation_id fk`, `variation_index int`, `fitting str`, `quote JSON`, `render JSON`, `variation JSON`, `status str`, `created_at`; unique (`user_id`, `generation_id`, `variation_index`).
- Test fixtures in `conftest.py`: `db` (Session), `client` (anonymous `TestClient`), `make_user(email, password="correct-horse", admin=False) -> User`, `login(email, password) -> TestClient` with its cookie. Before each test: `TRUNCATE` every table `RESTART IDENTITY CASCADE` and empty a per-test `tmp_path` upload dir (monkeypatch `settings.upload_dir`). Schema comes from `alembic upgrade head`, run once per session.

- [ ] **Step 1: `git init` and commit the prototype as the baseline**

```bash
git init && git add -A && git commit -m "chore: baseline prototype"
```

- [ ] **Step 2: Add Postgres and the test service**

`docker-compose.yml`: add `db` (`postgres:16-alpine`, `POSTGRES_USER/PASSWORD/DB=atelier`, volume `pgdata`, mount `./db/init` at `/docker-entrypoint-initdb.d`, healthcheck `pg_isready -U atelier`). `db/init/01-test-db.sql`: `CREATE DATABASE atelier_test;`. `Dockerfile`: stage `runtime` (current content) and stage `test` (`FROM runtime`, install `requirements-dev.txt`, copy `tests/`, `alembic/`, `alembic.ini`, `CMD ["pytest","-q"]`). `docker-compose.test.yml`: service `backend-test` building target `test`, env `DATABASE_URL=postgresql+psycopg://atelier:atelier@db:5432/atelier_test`, `AI_MOCK_DELAY_SECONDS=0`, depends on healthy `db`.

- [ ] **Step 3: Write the failing schema test** (`tests/test_schema.py`)

```python
from sqlalchemy import inspect

EXPECTED = {"users", "auth_sessions", "categories", "fabrics", "options", "prompt_templates",
            "settings", "photos", "generations", "orders"}

def test_migration_creates_all_tables(db):
    assert EXPECTED <= set(inspect(db.bind).get_table_names())

def test_order_is_unique_per_user_generation_variation(db):
    uniques = inspect(db.bind).get_unique_constraints("orders")
    assert any(set(u["column_names"]) == {"user_id", "generation_id", "variation_index"} for u in uniques)
```

- [ ] **Step 4: Run and see it fail**

Run: `docker compose -f docker-compose.yml -f docker-compose.test.yml run --rm --build backend-test`
Expected: FAIL (`ModuleNotFoundError: app.db` or missing tables).

- [ ] **Step 5: Implement `config.py`, `db.py`, `models.py`, Alembic env and `0001_initial.py`**

`alembic/env.py` reads `settings.database_url` and `Base.metadata`. Write `0001_initial.py` by autogenerate, then review it by hand.

- [ ] **Step 6: Run and see it pass** (same command). Expected: `2 passed`.

- [ ] **Step 7: Commit** — `git commit -am "feat(backend): postgres schema, alembic and test harness"` (add new files first).

---

### Task 2: Idempotent seed

**Files:**
- Create: `backend/app/seed.py`, `backend/tests/test_seed.py`
- Modify: `backend/app/data.py` (delete `FAKE_HISTORY`; convert `base_price`/`premium` to `base_price_cents`/`premium_cents` = dollars × 100; `SETTINGS["generation_price"]` → `"generation_price_cents": 100`)

**Interfaces:**
- Consumes: models from Task 1.
- Produces: `seed(db: Session, admin_email: str | None = None, admin_password: str | None = None) -> None` and a `__main__` that calls it with `settings.admin_email/admin_password`. Settings rows: `generation_price_cents`, `credit_on_purchase`, `variations_per_generation`, `ai_provider`, `openai_model`. `conftest.py` calls `seed(db)` after each truncate.

- [ ] **Step 1: Write failing tests**

```python
def test_seed_loads_catalog(db):
    seed(db)
    assert db.query(Fabric).count() == 9
    assert db.get(Category, "three_piece").base_price_cents == 149500
    assert db.get(Fabric, "f3").premium_cents == 32000
    assert db.get(Setting, "generation_price_cents").value == 100

def test_seed_is_idempotent_and_keeps_admin_edits(db):
    seed(db)
    db.get(Fabric, "f1").available = False; db.commit()
    seed(db)
    assert db.query(Fabric).count() == 9
    assert db.get(Fabric, "f1").available is False

def test_admin_created_only_from_env(db):
    seed(db)
    assert db.query(User).filter_by(is_admin=True).count() == 0
    seed(db, admin_email="Owner@Atelier.test", admin_password="long-enough-pw")
    admin = db.query(User).filter_by(is_admin=True).one()
    assert admin.email == "owner@atelier.test"
```

- [ ] **Step 2: Run, expect FAIL** (`ImportError: seed`).
- [ ] **Step 3: Implement `seed`** — insert rows whose primary key is missing; never update existing rows.
- [ ] **Step 4: Run, expect PASS.**
- [ ] **Step 5: Commit** — `feat(backend): idempotent seed from data.py`.

---

### Task 3: Accounts and sessions

**Files:**
- Create: `backend/app/auth.py`, `backend/tests/test_auth.py`
- Modify: `backend/app/main.py` (include `auth.router`)

**Interfaces:**
- Produces:
  - `hash_password(pw: str) -> str`, `verify_password(hash: str, pw: str) -> bool`.
  - `current_user(request, db) -> User` (401 `Log in to continue` if no valid, unexpired session), `optional_user(...) -> User | None`, `require_admin(user=Depends(current_user)) -> User` (403 `Admin only`).
  - Routes, all returning `UserOut = {id, email, name, is_admin}`:
    `POST /api/auth/register {email, name, password}` → 201 + cookie (409 `An account with this email already exists`; 422 if password < 8);
    `POST /api/auth/login {email, password}` → 200 + cookie;
    `POST /api/auth/logout` → 204, deletes the session row and clears the cookie;
    `GET /api/auth/me` → 200 or 401.

- [ ] **Step 1: Write failing tests**

```python
def test_register_sets_cookie_and_me_works(client):
    r = client.post("/api/auth/register", json={"email": "A@x.test", "name": "Ana", "password": "correct-horse"})
    assert r.status_code == 201 and "atelier_session" in r.cookies
    assert client.get("/api/auth/me").json()["email"] == "a@x.test"

def test_duplicate_email_case_insensitive(client, make_user):
    make_user("a@x.test")
    r = client.post("/api/auth/register", json={"email": "A@X.test", "name": "B", "password": "correct-horse"})
    assert r.status_code == 409

def test_login_failures_are_indistinguishable(client, make_user):
    make_user("a@x.test")
    wrong = client.post("/api/auth/login", json={"email": "a@x.test", "password": "nope-nope-nope"})
    unknown = client.post("/api/auth/login", json={"email": "b@x.test", "password": "nope-nope-nope"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json()["detail"] == unknown.json()["detail"] == "Email or password is incorrect"

def test_session_stored_hashed(db, login, make_user):
    make_user("a@x.test"); c = login("a@x.test", "correct-horse")
    token = c.cookies["atelier_session"]
    assert db.get(AuthSession, token) is None
    assert db.get(AuthSession, hashlib.sha256(token.encode()).hexdigest()) is not None

def test_logout_invalidates_session(login, make_user):
    make_user("a@x.test"); c = login("a@x.test", "correct-horse")
    token = c.cookies["atelier_session"]
    assert c.post("/api/auth/logout").status_code == 204
    c.cookies.set("atelier_session", token)
    assert c.get("/api/auth/me").status_code == 401

def test_expired_session_is_rejected(db, login, make_user):
    make_user("a@x.test"); c = login("a@x.test", "correct-horse")
    db.query(AuthSession).update({"expires_at": datetime.now(timezone.utc) - timedelta(seconds=1)}); db.commit()
    assert c.get("/api/auth/me").status_code == 401
```

- [ ] **Step 2: Run, expect FAIL.**
- [ ] **Step 3: Implement `auth.py`** with `argon2.PasswordHasher()` defaults.
- [ ] **Step 4: Run, expect PASS.**
- [ ] **Step 5: Commit** — `feat(backend): accounts and cookie sessions`.

---

### Task 4: Private uploads

**Files:**
- Create: `backend/app/storage.py`, `backend/app/routers/catalog.py` (upload and file routes only here; catalog GET moves in Task 5), `backend/tests/test_uploads.py`
- Modify: `backend/app/main.py` (remove the `StaticFiles` mount, `_save_upload`, and the upload routes)

**Interfaces:**
- Produces:
  - `save_image(file: UploadFile, kind: Literal["photo","fabric"]) -> str` (relative path under `settings.upload_dir`); raises 415 `Upload a JPG, PNG or WEBP image.` / 413 `Image is larger than 8 MB.`. Verify with `PIL.Image.open(...).verify()` and format in `{"JPEG","PNG","WEBP"}`; the extension comes from the detected format, never from the client.
  - `file_response(rel_path: str) -> FileResponse` with `Cache-Control: private, max-age=3600`.
  - `POST /api/photos/upload` (login) → `{id, url: "/api/photos/{id}/file"}`; `GET /api/photos/{id}/file` (owner only).
  - `POST /api/fabrics/upload` (login) → fabric dict with `image_url: "/api/fabrics/{id}/image"`, `owner_id` = user, `available=False`, `pattern="image"`; `GET /api/fabrics/{id}/image` (owner only).
- Test helper in conftest: `png_bytes() -> bytes` (a real 4×4 PNG built with Pillow).

- [ ] **Step 1: Write failing tests**

```python
def test_upload_requires_login(client):
    assert client.post("/api/photos/upload", files={"file": ("a.png", png_bytes(), "image/png")}).status_code == 401

def test_photo_roundtrip_for_owner(login, make_user):
    make_user("a@x.test"); c = login("a@x.test", "correct-horse")
    up = c.post("/api/photos/upload", files={"file": ("a.png", png_bytes(), "image/png")}).json()
    r = c.get(up["url"])
    assert r.status_code == 200 and r.content == png_bytes()

def test_photo_of_other_user_is_404(login, make_user):
    make_user("a@x.test"); make_user("b@x.test")
    a, b = login("a@x.test", "correct-horse"), login("b@x.test", "correct-horse")
    up = a.post("/api/photos/upload", files={"file": ("a.png", png_bytes(), "image/png")}).json()
    assert b.get(up["url"]).status_code == 404

def test_upload_rejects_fake_png(login, make_user):
    make_user("a@x.test"); c = login("a@x.test", "correct-horse")
    r = c.post("/api/photos/upload", files={"file": ("a.png", b"#!/bin/sh\necho hi", "image/png")})
    assert r.status_code == 415

def test_upload_rejects_over_8mb(login, make_user):
    make_user("a@x.test"); c = login("a@x.test", "correct-horse")
    big = png_bytes() + b"\0" * (8 * 1024 * 1024)
    assert c.post("/api/photos/upload", files={"file": ("a.png", big, "image/png")}).status_code == 413

def test_uploads_are_not_publicly_mounted(client):
    assert client.get("/api/uploads/anything.png").status_code == 404
```

- [ ] **Step 2: Run, expect FAIL.**
- [ ] **Step 3: Implement `storage.py` and the four routes.**
- [ ] **Step 4: Run, expect PASS.**
- [ ] **Step 5: Commit** — `feat(backend): private persistent uploads`.

---

### Task 5: Catalog and admin on the database

**Files:**
- Create: `backend/app/prompts.py`, `backend/app/routers/admin.py`, `backend/tests/test_admin.py`
- Modify: `backend/app/routers/catalog.py` (add `GET /api/catalog`), `backend/app/main.py` (remove the moved routes)

**Interfaces:**
- Consumes: `require_admin` (Task 3), `seed` (Task 2).
- Produces:
  - `prompts.PLACEHOLDERS` (same 8 names as the prototype), `prompts.validate_template(text: str) -> None` (422 `{category}: invalid placeholder {name}`), `prompts.build_prompt(db, request: GenerationRequest, scene: dict) -> str` (Task 6 calls it).
  - `GET /api/catalog` (public): `{categories[base_price_cents], fabrics[premium_cents] (available, owner_id null, ordered by position), options (enabled only), generation_price_cents, variations_per_generation}`.
  - Admin routes (all `require_admin`), same paths as the prototype: `GET/POST /api/admin/fabrics`, `PATCH /api/admin/fabrics/{id}` (`available`, `premium_cents`), `DELETE /api/admin/fabrics/{id}` (409 `Fabric is used by existing designs; hide it instead` if any generation references it), `GET /api/admin/options`, `PATCH /api/admin/options/{group}/{id}?enabled=`, `GET/PUT /api/admin/prompts`, `GET/PATCH /api/admin/settings` (`generation_price_cents` 0–2000, `credit_on_purchase`, `variations_per_generation` 1–4), `GET /api/admin/stats` → `{generations, ai_revenue_cents, ai_credited_cents, orders, order_revenue_cents, conversion, recent_generations, orders_list}` from rows only.

- [ ] **Step 1: Write failing tests**

```python
def test_catalog_is_public_and_in_cents(client):
    c = client.get("/api/catalog").json()
    assert c["generation_price_cents"] == 100
    assert {f["id"] for f in c["fabrics"]} >= {"f1", "f9"}

def test_admin_routes_need_admin(client, login, make_user):
    make_user("c@x.test"); cust = login("c@x.test", "correct-horse")
    assert client.get("/api/admin/stats").status_code == 401
    assert cust.get("/api/admin/stats").status_code == 403

def test_hidden_fabric_leaves_catalog(admin, client):
    admin.patch("/api/admin/fabrics/f2", json={"available": False})
    assert "f2" not in {f["id"] for f in client.get("/api/catalog").json()["fabrics"]}

def test_customer_uploaded_fabric_never_in_catalog(customer, client):
    fid = customer.post("/api/fabrics/upload", files={"file": ("f.png", png_bytes(), "image/png")}).json()["id"]
    assert fid not in {f["id"] for f in client.get("/api/catalog").json()["fabrics"]}

def test_delete_used_fabric_conflicts(admin, customer_with_generation):  # generation uses f1
    assert admin.delete("/api/admin/fabrics/f1").status_code == 409

def test_delete_unused_fabric(admin):
    assert admin.delete("/api/admin/fabrics/f9").status_code == 200

def test_last_enabled_option_cannot_be_disabled(admin):
    for o in ("notch", "peak"):
        admin.patch(f"/api/admin/options/lapel/{o}?enabled=false")
    assert admin.patch("/api/admin/options/lapel/shawl?enabled=false").status_code == 422

def test_bad_prompt_placeholder_rejected(admin):
    r = admin.put("/api/admin/prompts", json={"prompts": {"two_piece": "bad {nope}"}})
    assert r.status_code == 422 and "nope" in r.json()["detail"]

def test_settings_persist(admin, db):
    admin.patch("/api/admin/settings", json={"generation_price_cents": 150})
    assert db.get(Setting, "generation_price_cents").value == 150

def test_stats_start_at_zero(admin):
    s = admin.get("/api/admin/stats").json()
    assert s["generations"] == 0 and s["order_revenue_cents"] == 0
```

Add to conftest: `admin` fixture (seeded with `admin_email="admin@x.test"`, logged in), `customer` fixture (a logged-in customer `c@x.test`) and `customer_with_generation` (logged-in customer who generated one two-piece in `f1`; uses Task 6's endpoint, so write this test in Task 5 but mark it `@pytest.mark.skip(reason="needs Task 6")` and remove the skip in Task 6 Step 4).

- [ ] **Step 2: Run, expect FAIL.**
- [ ] **Step 3: Implement `prompts.py`, the catalog GET and `routers/admin.py`.**
- [ ] **Step 4: Run, expect PASS** (one skipped).
- [ ] **Step 5: Commit** — `feat(backend): catalog and admin backed by postgres`.

---

### Task 6: Generations, wallet and orders per customer

**Files:**
- Create: `backend/app/routers/customer.py`, `backend/tests/test_customer_flow.py`
- Modify: `backend/app/main.py` (now app assembly only: CORS removed since nginx serves same-origin, include `auth`, `catalog`, `customer`, `admin` routers, `/api/health`)

**Interfaces:**
- Consumes: `current_user`, `build_prompt`, models.
- Produces (all `current_user`):
  - `POST /api/generations` with the prototype's `GenerationRequest` body → generation `{id, request, photo_url, variations, charge_cents, credited, provider, model}`. 422 `Fabric is no longer available` if the fabric is hidden (unless the user owns it), missing, or owned by someone else; 422 for a disabled option; 404 for a `photo_id` not owned by the user. `await asyncio.sleep(settings.ai_mock_delay_seconds)`.
  - `GET /api/generations/{id}` (owner only).
  - `GET /api/wallet` → `{generations, total_charged_cents, credit_available_cents}` for this user.
  - `POST /api/orders/quote?generation_id=` → `{base_cents, fabric_premium_cents, subtotal_cents, ai_credit_cents, total_cents}`.
  - `POST /api/orders {generation_id, variation_index, fitting}` → order with `customer: {name, email}` from the account, `quote`, `render` (as in the prototype), `variation`, `status: "Awaiting fitting"`. Order ids `AT-1001`, `AT-1002`… Repeat of the same `(user, generation, variation)` returns the existing order with 200.
  - `GET /api/orders` → this user's orders, newest first.
- Credit algorithm (inside one transaction):
  ```
  gens = SELECT generations WHERE user_id = :me AND credited_order_id IS NULL FOR UPDATE
  credit = sum(g.charge_cents) if setting credit_on_purchase else 0
  insert order with quote(ai_credit_cents=credit, total_cents=max(0, subtotal - credit))
  if credit: UPDATE those gens SET credited_order_id = order.id
  ```
  On `IntegrityError` from the unique constraint, roll back and return the existing order.

- [ ] **Step 1: Write failing tests**

```python
def test_generation_charges_owner_only(login, make_user):
    a, b = two logged-in customers
    a.post("/api/generations", json=TWO_PIECE)
    assert a.get("/api/wallet").json()["credit_available_cents"] == 100
    assert b.get("/api/wallet").json()["credit_available_cents"] == 0

def test_order_credits_only_own_generations(...):
    # a generates twice, b once; a orders
    assert order["quote"]["ai_credit_cents"] == 200
    assert b.get("/api/wallet").json()["credit_available_cents"] == 100

def test_order_total_math(...):  # two_piece + f3
    q = order["quote"]
    assert (q["subtotal_cents"], q["ai_credit_cents"], q["total_cents"]) == (151500, 100, 151400)

def test_repeat_order_returns_same_order(...):
    first = c.post("/api/orders", json=body).json(); second = c.post("/api/orders", json=body)
    assert second.status_code == 200 and second.json()["id"] == first["id"]

def test_concurrent_orders_credit_once(...):
    # two different generations by the same user, two threads each POST /api/orders
    # with its own TestClient sharing the cookie, started together with threading.Barrier(2)
    credits = sorted(o["quote"]["ai_credit_cents"] for o in results)
    assert credits == [0, 200]

def test_no_credit_when_setting_off(admin, ...):
    admin.patch("/api/admin/settings", json={"credit_on_purchase": False})
    assert order["quote"]["ai_credit_cents"] == 0

def test_generate_with_hidden_fabric_is_422(admin, customer):
    admin.patch("/api/admin/fabrics/f3", json={"available": False})
    r = customer.post("/api/generations", json={**TWO_PIECE, "fabric_id": "f3"})
    assert r.status_code == 422 and r.json()["detail"] == "Fabric is no longer available"

def test_cannot_use_other_users_fabric_or_photo(...):  # 422 for fabric, 404 for photo_id

def test_generate_with_disabled_option_is_422(admin, customer):
    admin.patch("/api/admin/options/lapel/notch?enabled=false")
    assert customer.post("/api/generations", json=TWO_PIECE).status_code == 422

def test_other_users_generation_is_404(...):
    assert b.get(f"/api/generations/{gid}").status_code == 404
    assert b.post(f"/api/orders/quote?generation_id={gid}").status_code == 404
    assert b.post("/api/orders", json={"generation_id": gid, "variation_index": 0, "fitting": "in_store"}).status_code == 404

def test_order_snapshot_survives_catalog_edit(admin, ...):
    admin.patch("/api/admin/fabrics/f3", json={"premium_cents": 99900})
    assert c.get("/api/orders").json()[0]["quote"]["fabric_premium_cents"] == 32000

def test_generation_requires_login(client):
    assert client.post("/api/generations", json=TWO_PIECE).status_code == 401
```

`TWO_PIECE = {"category": "two_piece", "fabric_id": "f3", "lapel": "notch", "buttons": "sb2", "button_finish": "horn", "trousers": None, "photo_id": None}`.

- [ ] **Step 2: Run, expect FAIL.**
- [ ] **Step 3: Implement `routers/customer.py`** following the credit algorithm above.
- [ ] **Step 4: Remove the skip from `test_delete_used_fabric_conflicts`; run the whole suite, expect all PASS.**
- [ ] **Step 5: Commit** — `feat(backend): per-customer generations, wallet and orders`.

---

### Task 7: Frontend accounts and cents

**Files:**
- Create: `frontend/src/auth.jsx`, `frontend/src/pages/Login.jsx`, `frontend/e2e/smoke.mjs`
- Modify: `frontend/src/api.js`, `frontend/src/App.jsx`, `frontend/src/pages/Designer.jsx`, `frontend/src/pages/Orders.jsx`, `frontend/src/pages/Admin.jsx`, `frontend/package.json` (devDependency `playwright-core@^1`, script `"smoke": "node e2e/smoke.mjs"`)

**Interfaces:**
- Consumes: the API from Tasks 3–6.
- Produces:
  - `api.auth.{register(data), login(data), logout(), me()}`; `request()` throws `ApiError` with `.status`; `money(cents: number) -> string` (`money(100) === "$1"`, `money(151400) === "$1,514"`, `money(150) === "$1.50"`).
  - `AuthProvider` / `useAuth() -> {user, loading, login, register, logout, refresh}`.
  - Route `#/login?next=<route>`: one page with a sign in / create account switch.
- Behaviour:
  - Landing and catalog browsing work signed out. Upload, generate and order redirect to `#/login?next=design` when signed out.
  - On a 401 mid-flow, the designer state (`step, design, photo, generation, picked`) is kept in `sessionStorage` key `atelier.design` and restored after login.
  - `#/admin` and `#/orders` need a session; `#/admin` shows "Admin only" for customers.
  - Header: wallet shown only when signed in; the user's name and "Sign out" on the right.
  - Order form: name and email shown read-only from the account; only the fitting select stays.
  - Admin pricing input stays in dollars and converts to cents on save.
  - Every `*_cents` field from the API goes through `money()`.

- [ ] **Step 1: Write `e2e/smoke.mjs`** — adapt the prototype's screenshot flow: register `smoke+<timestamp>@example.test`, run the full journey with a PNG upload, assert the order page shows `AI preview credit −$1` and `Total $1,014` (sport jacket + Prince of Wales), then sign out and assert `#/admin` sends the browser to the login page. Exit code 1 on any failed assertion or page error. Chrome path from `CHROME_PATH` (default `/usr/bin/google-chrome`), base URL from `BASE_URL` (default `http://localhost:8080`).
- [ ] **Step 2: Run against the current stack, expect FAIL** — `cd frontend && npm i && npm run smoke` (no register route yet).
- [ ] **Step 3: Implement the frontend changes above.**
- [ ] **Step 4: Build and smoke** — `npm run build` passes with no warnings; `docker compose up -d --build && npm run smoke` exits 0.
- [ ] **Step 5: Commit** — `feat(frontend): accounts, private uploads and cents`.

---

### Task 8: Production compose and docs

**Files:**
- Create: `backend/entrypoint.sh`, `.env.example`
- Modify: `backend/Dockerfile` (runtime stage `ENTRYPOINT ["./entrypoint.sh"]`), `docker-compose.yml`, `README.md`

**Interfaces:**
- `entrypoint.sh`: `set -e; alembic upgrade head; python -m app.seed; exec uvicorn app.main:app --host 0.0.0.0 --port 8000`.
- `docker-compose.yml`: backend gets `env_file: .env`, volume `uploads:/data/uploads`, depends on healthy `db`; the `db` port is not published; named volumes `pgdata`, `uploads`.
- `.env.example`: `POSTGRES_PASSWORD=change-me`, `DATABASE_URL=postgresql+psycopg://atelier:change-me@db:5432/atelier`, `ADMIN_EMAIL=`, `ADMIN_PASSWORD=`, `COOKIE_SECURE=false`, `AI_MOCK_DELAY_SECONDS=1.8`. `.env` is gitignored.

- [ ] **Step 1: Fresh start** — `cp .env.example .env`, set the admin vars, `docker compose down -v && docker compose up -d --build`; `curl -s localhost:8080/api/catalog` returns 9 fabrics; `docker compose logs backend` shows the migration and seed with no traceback.
- [ ] **Step 2: Smoke** — `cd frontend && npm run smoke` exits 0.
- [ ] **Step 3: Restart persistence (Review Focus 5)** — note the smoke order id and photo URL, run `docker compose down && docker compose up -d`, log in as the smoke user, and check `GET /api/orders` still lists that order and the photo URL still returns 200.
- [ ] **Step 4: Full test suite** — `docker compose -f docker-compose.yml -f docker-compose.test.yml run --rm --build backend-test` → all pass.
- [ ] **Step 5: README** — replace "All data is fake and in memory" with setup (`.env`), admin bootstrap, the test command and the smoke command.
- [ ] **Step 6: Commit** — `chore: production compose, entrypoint and docs`.

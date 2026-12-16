import io
import warnings

# starlette 0.41 (pinned via fastapi 0.115) imports anyio's deprecated
# anyio.abc.BlockingPortal alias in testclient.py; anyio 4.16 warns about it.
# Third-party and harmless; drop this when fastapi/starlette is upgraded.
warnings.filterwarnings("ignore", message="The anyio.abc.BlockingPortal alias is deprecated",
                        category=DeprecationWarning)

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import text

from app.config import settings
from app.db import Base, SessionLocal, engine
from app import models
from app.auth import hash_password
from app.seed import seed


@pytest.fixture(scope="session", autouse=True)
def _schema():
    dbname = engine.url.database or ""
    if not dbname.endswith("_test"):
        pytest.exit(f"Refusing to wipe database {dbname!r}: name must end in '_test'", returncode=2)
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))
    command.upgrade(Config("alembic.ini"), "head")
    yield


@pytest.fixture(autouse=True)
def _clean(_schema, tmp_path, monkeypatch):
    tables = ", ".join(f'"{t.name}"' for t in Base.metadata.sorted_tables)
    with engine.begin() as conn:
        conn.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
        conn.execute(text("ALTER SEQUENCE order_number_seq RESTART WITH 1001"))
    with SessionLocal() as session:
        seed(session)
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir()
    monkeypatch.setattr(settings, "upload_dir", upload_dir)
    yield


@pytest.fixture
def db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def client():
    from app.main import app
    with TestClient(app) as c:
        yield c


@pytest.fixture
def make_user(db):
    def _make(email, password="correct-horse", admin=False):
        user = models.User(email=email, name=email.split("@")[0],
                           password_hash=hash_password(password), is_admin=admin)
        db.add(user)
        db.commit()
        return user
    return _make


@pytest.fixture
def login():
    from app.main import app

    def _login(email, password):
        c = TestClient(app)
        r = c.post("/api/auth/login", json={"email": email, "password": password})
        assert r.status_code == 200, r.text
        return c
    return _login


def png_bytes() -> bytes:
    """A real 4x4 PNG; identical bytes on every call."""
    buf = io.BytesIO()
    Image.new("RGB", (4, 4), (180, 40, 40)).save(buf, format="PNG")
    return buf.getvalue()


@pytest.fixture(name="png_bytes")
def _png_bytes_fixture():
    return png_bytes


@pytest.fixture
def admin(db, login):
    seed(db, admin_email="admin@x.test", admin_password="admin-password-1")
    return login("admin@x.test", "admin-password-1")


@pytest.fixture
def customer(make_user, login):
    make_user("c@x.test")
    return login("c@x.test", "correct-horse")


@pytest.fixture
def customer_with_generation(customer):
    r = customer.post("/api/generations", json={
        "category": "two_piece", "fabric_id": "f1", "lapel": "notch", "buttons": "sb2",
        "button_finish": "horn", "trousers": None, "photo_id": None})
    assert r.status_code == 200, r.text
    return customer

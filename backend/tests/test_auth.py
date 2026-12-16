import hashlib
from datetime import datetime, timedelta, timezone

from app.models import AuthSession


def test_register_sets_cookie_and_me_works(client):
    r = client.post("/api/auth/register", json={"email": "A@x.test", "name": "Ana", "password": "correct-horse"})
    assert r.status_code == 201 and "atelier_session" in r.cookies
    assert client.get("/api/auth/me").json()["email"] == "a@x.test"


def test_duplicate_email_case_insensitive(client, make_user):
    make_user("a@x.test")
    r = client.post("/api/auth/register", json={"email": "A@X.test", "name": "B", "password": "correct-horse"})
    assert r.status_code == 409
    assert r.json()["detail"] == "An account with this email already exists"


def test_register_short_password_rejected(client):
    r = client.post("/api/auth/register", json={"email": "a@x.test", "name": "A", "password": "short"})
    assert r.status_code == 422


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


def test_me_anonymous_message(client):
    r = client.get("/api/auth/me")
    assert r.status_code == 401 and r.json()["detail"] == "Log in to continue"


def test_cookie_flags(client):
    r = client.post("/api/auth/register", json={"email": "a@x.test", "name": "A", "password": "correct-horse"})
    h = r.headers["set-cookie"].lower()
    assert "httponly" in h and "samesite=lax" in h and "max-age=2592000" in h and "path=/" in h

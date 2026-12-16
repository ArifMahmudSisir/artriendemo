from tests.conftest import png_bytes
from app import models


def test_upload_requires_login(client):
    assert client.post("/api/photos/upload", files={"file": ("a.png", png_bytes(), "image/png")}).status_code == 401


def test_photo_roundtrip_for_owner(login, make_user):
    make_user("a@x.test"); c = login("a@x.test", "correct-horse")
    up = c.post("/api/photos/upload", files={"file": ("a.png", png_bytes(), "image/png")}).json()
    r = c.get(up["url"])
    assert r.status_code == 200 and r.content == png_bytes()
    assert r.headers["cache-control"] == "private, max-age=3600"
    assert r.headers["content-type"] == "image/png"


def test_photo_of_other_user_is_404(login, make_user):
    make_user("a@x.test"); make_user("b@x.test")
    a, b = login("a@x.test", "correct-horse"), login("b@x.test", "correct-horse")
    up = a.post("/api/photos/upload", files={"file": ("a.png", png_bytes(), "image/png")}).json()
    assert b.get(up["url"]).status_code == 404


def test_photo_file_requires_login(login, make_user, client):
    make_user("a@x.test"); a = login("a@x.test", "correct-horse")
    up = a.post("/api/photos/upload", files={"file": ("a.png", png_bytes(), "image/png")}).json()
    assert client.get(up["url"]).status_code == 401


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


def test_extension_comes_from_detected_format(login, make_user, db):
    make_user("a@x.test"); c = login("a@x.test", "correct-horse")
    up = c.post("/api/photos/upload", files={"file": ("evil.php", png_bytes(), "text/plain")}).json()
    assert db.get(models.Photo, up["id"]).path.endswith(".png")


def test_fabric_upload_and_owner_only_image(login, make_user):
    make_user("a@x.test"); make_user("b@x.test")
    a, b = login("a@x.test", "correct-horse"), login("b@x.test", "correct-horse")
    f = a.post("/api/fabrics/upload", files={"file": ("a.png", png_bytes(), "image/png")}).json()
    assert f["id"].startswith("custom-") and f["custom"] is True
    assert f["available"] is False and f["pattern"] == "image"
    assert f["image_url"] == f"/api/fabrics/{f['id']}/image"
    assert a.get(f["image_url"]).content == png_bytes()
    assert b.get(f["image_url"]).status_code == 404


def test_catalog_fabric_has_no_image_route(login, make_user):
    make_user("a@x.test"); a = login("a@x.test", "correct-horse")
    assert a.get("/api/fabrics/nope/image").status_code == 404

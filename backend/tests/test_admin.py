import pytest

from app.models import Setting
from tests.conftest import png_bytes


def test_catalog_is_public_and_in_cents(client):
    c = client.get("/api/catalog").json()
    assert c["generation_price_cents"] == 100
    assert {f["id"] for f in c["fabrics"]} >= {"f1", "f9"}
    assert "base_price_cents" in c["categories"][0]
    assert "owner_id" not in c["fabrics"][0]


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


@pytest.mark.skip(reason="needs Task 6")
def test_delete_used_fabric_conflicts(admin, customer_with_generation):  # generation uses f1
    assert admin.delete("/api/admin/fabrics/f1").status_code == 409


def test_delete_unused_fabric(admin):
    assert admin.delete("/api/admin/fabrics/f9").status_code == 200


def test_add_fabric(admin, client):
    r = admin.post("/api/admin/fabrics", json={"name": "New", "color": "#112233", "pattern": "solid", "premium_cents": 1500})
    assert r.status_code == 200
    f = r.json()
    assert f["id"].startswith("f") and f["premium_cents"] == 1500 and f["available"] is True
    assert f["id"] in {x["id"] for x in client.get("/api/catalog").json()["fabrics"]}


def test_last_enabled_option_cannot_be_disabled(admin):
    for o in ("notch", "peak"):
        admin.patch(f"/api/admin/options/lapel/{o}?enabled=false")
    assert admin.patch("/api/admin/options/lapel/shawl?enabled=false").status_code == 422
    assert admin.patch("/api/admin/options/nope/x?enabled=false").status_code == 404


def test_bad_prompt_placeholder_rejected(admin):
    r = admin.put("/api/admin/prompts", json={"prompts": {"two_piece": "bad {nope}"}})
    assert r.status_code == 422 and "nope" in r.json()["detail"]


def test_prompt_saved(admin):
    r = admin.put("/api/admin/prompts", json={"prompts": {"two_piece": "A {lapel} suit"}})
    assert r.json()["prompts"]["two_piece"] == "A {lapel} suit"


def test_settings_persist(admin, db):
    admin.patch("/api/admin/settings", json={"generation_price_cents": 150})
    assert db.get(Setting, "generation_price_cents").value == 150


def test_stats_start_at_zero(admin):
    s = admin.get("/api/admin/stats").json()
    assert s["generations"] == 0 and s["order_revenue_cents"] == 0 and s["conversion"] == 0.0

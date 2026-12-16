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


@pytest.mark.parametrize("bad", ["{lapel.foo}", "{fabric_name.__class__}", "{fabric_name[0]}",
                                 "{lapel!r}", "{lapel:>10}", "{}", "{lapel"])
def test_unsafe_placeholder_forms_rejected(admin, bad):
    r = admin.put("/api/admin/prompts", json={"prompts": {"two_piece": bad}})
    assert r.status_code == 422


def test_literal_braces_allowed(admin):
    r = admin.put("/api/admin/prompts", json={"prompts": {"two_piece": "{{x}} {lapel}"}})
    assert r.status_code == 200


# ---- aggregates and serializers (rows inserted directly) ----
def _seed_rows(db, make_user):
    from datetime import datetime, timedelta, timezone
    from app.models import Generation, Order, Photo
    u = make_user("buyer@x.test")
    db.add(Photo(id="ph1", owner_id=u.id, path="p.png"))
    db.flush()
    base = datetime(2026, 1, 1, tzinfo=timezone.utc)
    for i in range(12):
        db.add(Generation(
            id=f"g{i:02d}", user_id=u.id, fabric_id="f1", photo_id="ph1" if i == 0 else None,
            request={"category": "two_piece", "fabric_id": "f1"},
            variations=[{"prompt": f"prompt {i}"}], charge_cents=100,
            credited_order_id="AT-1" if i == 0 else None, provider="mock", model="m",
            created_at=base + timedelta(minutes=i)))
    db.flush()
    db.add(Order(id="AT-1", user_id=u.id, generation_id="g00", variation_index=0,
                 fitting="in_store", quote={"total_cents": 25000}, render={"k": 1},
                 variation={"index": 0}, status="Received"))
    db.commit()
    return u


def test_stats_aggregates(admin, db, make_user):
    _seed_rows(db, make_user)
    s = admin.get("/api/admin/stats").json()
    assert s["generations"] == 12
    assert s["ai_revenue_cents"] == 1200
    assert s["ai_credited_cents"] == 100
    assert s["orders"] == 1 and s["order_revenue_cents"] == 25000
    assert s["conversion"] == 8.3
    rg = s["recent_generations"]
    assert len(rg) == 10
    assert rg[0]["id"] == "g11" and rg[0]["prompt"] == "prompt 11"
    assert rg[-1]["id"] == "g02"
    assert rg[0]["charge_cents"] == 100 and rg[0]["credited"] is False
    assert isinstance(rg[0]["created_at"], float)


def test_stats_orders_list_shape(admin, db, make_user):
    _seed_rows(db, make_user)
    o = admin.get("/api/admin/stats").json()["orders_list"][0]
    assert o["id"] == "AT-1" and o["fitting"] == "in_store" and o["status"] == "Received"
    assert o["customer"] == {"name": "buyer", "email": "buyer@x.test"}
    assert o["generation_id"] == "g00" and o["variation"] == {"index": 0}
    assert o["request"]["category"] == "two_piece"
    assert o["photo_url"] == "/api/photos/ph1/file"
    assert o["quote"] == {"total_cents": 25000} and o["render"] == {"k": 1}
    assert isinstance(o["created_at"], float)


def test_delete_used_fabric_conflicts_direct(admin, db, make_user):
    _seed_rows(db, make_user)
    r = admin.delete("/api/admin/fabrics/f1")
    assert r.status_code == 409
    assert r.json()["detail"] == "Fabric is used by existing designs; hide it instead"

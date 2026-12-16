import threading

from fastapi.testclient import TestClient

from app.auth import COOKIE_NAME
from app.db import engine
from app.models import Generation, Order

TWO_PIECE = {"category": "two_piece", "fabric_id": "f3", "lapel": "notch", "buttons": "sb2",
             "button_finish": "horn", "trousers": None, "photo_id": None}


def _two(make_user, login):
    make_user("a@x.test")
    make_user("b@x.test")
    return login("a@x.test", "correct-horse"), login("b@x.test", "correct-horse")


def _generate(c, **overrides):
    r = c.post("/api/generations", json={**TWO_PIECE, **overrides})
    assert r.status_code == 200, r.text
    return r.json()


def _order(c, gid, index=0, fitting="in_store"):
    return c.post("/api/orders", json={"generation_id": gid, "variation_index": index, "fitting": fitting})


def test_generation_shape(customer):
    g = _generate(customer)
    assert len(g["id"]) == 10
    assert g["charge_cents"] == 100 and g["credited"] is False and g["photo_url"] is None
    assert g["provider"] == "mock" and g["model"] == "gpt-image-1"
    assert len(g["variations"]) == 4
    v = g["variations"][0]
    assert v["index"] == 0 and 1000 <= v["seed"] <= 9999 and "Prince of Wales" in v["prompt"]
    assert v["setting"] == "Neutral grey studio backdrop"
    assert customer.get(f"/api/generations/{g['id']}").json()["id"] == g["id"]


def test_generation_charges_owner_only(login, make_user):
    a, b = _two(make_user, login)
    _generate(a)
    assert a.get("/api/wallet").json() == {"generations": 1, "total_charged_cents": 100, "credit_available_cents": 100}
    assert b.get("/api/wallet").json()["credit_available_cents"] == 0


def test_order_credits_only_own_generations(login, make_user):
    a, b = _two(make_user, login)
    g1 = _generate(a)
    _generate(a)
    _generate(b)
    order = _order(a, g1["id"]).json()
    assert order["quote"]["ai_credit_cents"] == 200
    assert a.get("/api/wallet").json()["credit_available_cents"] == 0
    assert b.get("/api/wallet").json()["credit_available_cents"] == 100
    assert a.get(f"/api/generations/{g1['id']}").json()["credited"] is True


def test_order_total_math(customer):
    g = _generate(customer)
    q = customer.post(f"/api/orders/quote?generation_id={g['id']}").json()
    assert q == {"base_cents": 119500, "fabric_premium_cents": 32000, "subtotal_cents": 151500,
                 "ai_credit_cents": 100, "total_cents": 151400}
    r = _order(customer, g["id"], fitting="home_visit")
    assert r.status_code == 200, r.text
    order = r.json()
    q = order["quote"]
    assert (q["subtotal_cents"], q["ai_credit_cents"], q["total_cents"]) == (151500, 100, 151400)
    assert order["id"] == "AT-1001" and order["status"] == "Awaiting fitting"
    assert order["customer"] == {"name": "c", "email": "c@x.test"}
    assert order["fitting"] == "home_visit"
    assert order["variation"]["index"] == 0
    assert order["render"]["fabric"]["id"] == "f3" and order["render"]["category_name"] == "Two-Piece Suit"
    assert order["render"]["trousers"] is None and order["render"]["finish_color"]
    assert _order(customer, g["id"], index=1).json()["id"] == "AT-1002"


def test_bad_variation_index_is_422(customer):
    g = _generate(customer)
    assert _order(customer, g["id"], index=4).status_code == 422


def test_repeat_order_returns_same_order(customer):
    g = _generate(customer)
    first = _order(customer, g["id"]).json()
    second = _order(customer, g["id"])
    assert second.status_code == 200 and second.json()["id"] == first["id"]
    assert len(customer.get("/api/orders").json()) == 1


def _order_concurrently(customer, gids):
    """POST /api/orders for each generation id at the same moment, one thread each."""
    from app.main import app
    cookie = customer.cookies.get(COOKIE_NAME)
    barrier = threading.Barrier(len(gids))
    results, errors = [], []

    def place(gid):
        try:
            c = TestClient(app, cookies={COOKIE_NAME: cookie})
            barrier.wait()
            r = _order(c, gid)
            assert r.status_code == 200, r.text
            results.append(r.json())
        except Exception as exc:  # surfaced below
            errors.append(exc)

    threads = [threading.Thread(target=place, args=(gid,)) for gid in gids]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors, errors
    return results


def test_concurrent_orders_credit_once(customer, db):
    g1 = _generate(customer)
    g2 = _generate(customer)
    results = _order_concurrently(customer, [g1["id"], g2["id"]])
    credits = sorted(o["quote"]["ai_credit_cents"] for o in results)
    assert credits == [0, 200]
    assert customer.get("/api/wallet").json()["credit_available_cents"] == 0
    credited_to = {db.get(Generation, g["id"]).credited_order_id for g in (g1, g2)}
    winner = next(o["id"] for o in results if o["quote"]["ai_credit_cents"] == 200)
    assert credited_to == {winner}


def test_concurrent_duplicate_order_returns_one_order(customer, db):
    g = _generate(customer)
    results = _order_concurrently(customer, [g["id"], g["id"]])
    assert len({o["id"] for o in results}) == 1
    assert db.query(Order).count() == 1
    assert db.query(Order).one().quote["ai_credit_cents"] == 100
    assert customer.get("/api/wallet").json() == {
        "generations": 1, "total_charged_cents": 100, "credit_available_cents": 0}


def test_generation_releases_db_connection_while_waiting(customer, monkeypatch):
    import app.routers.customer as customer_router
    checked_out = []
    real_sleep = customer_router.asyncio.sleep

    async def fake_sleep(seconds):
        checked_out.append(engine.pool.checkedout())
        await real_sleep(seconds)

    monkeypatch.setattr(customer_router.asyncio, "sleep", fake_sleep)
    _generate(customer)
    assert checked_out == [0]


def test_no_credit_when_setting_off(admin, customer):
    admin.patch("/api/admin/settings", json={"credit_on_purchase": False})
    g = _generate(customer)
    order = _order(customer, g["id"]).json()
    assert order["quote"]["ai_credit_cents"] == 0 and order["quote"]["total_cents"] == 151500


def test_generate_with_hidden_fabric_is_422(admin, customer):
    admin.patch("/api/admin/fabrics/f3", json={"available": False})
    r = customer.post("/api/generations", json={**TWO_PIECE, "fabric_id": "f3"})
    assert r.status_code == 422 and r.json()["detail"] == "Fabric is no longer available"


def test_unknown_fabric_is_422(customer):
    r = customer.post("/api/generations", json={**TWO_PIECE, "fabric_id": "nope"})
    assert r.status_code == 422 and r.json()["detail"] == "Fabric is no longer available"


def test_own_uploaded_fabric_and_photo_work(customer, png_bytes):
    fid = customer.post("/api/fabrics/upload", files={"file": ("f.png", png_bytes(), "image/png")}).json()["id"]
    pid = customer.post("/api/photos/upload", files={"file": ("p.png", png_bytes(), "image/png")}).json()["id"]
    g = _generate(customer, fabric_id=fid, photo_id=pid)
    assert g["photo_url"] == f"/api/photos/{pid}/file"
    assert "customer-supplied fabric image" in g["variations"][0]["prompt"]


def test_cannot_use_other_users_fabric_or_photo(login, make_user, png_bytes):
    a, b = _two(make_user, login)
    fid = a.post("/api/fabrics/upload", files={"file": ("f.png", png_bytes(), "image/png")}).json()["id"]
    pid = a.post("/api/photos/upload", files={"file": ("p.png", png_bytes(), "image/png")}).json()["id"]
    r = b.post("/api/generations", json={**TWO_PIECE, "fabric_id": fid})
    assert r.status_code == 422 and r.json()["detail"] == "Fabric is no longer available"
    assert b.post("/api/generations", json={**TWO_PIECE, "photo_id": pid}).status_code == 404
    assert b.post("/api/generations", json={**TWO_PIECE, "photo_id": "nope"}).status_code == 404


def test_generate_with_disabled_option_is_422(admin, customer):
    admin.patch("/api/admin/options/lapel/notch?enabled=false")
    r = customer.post("/api/generations", json=TWO_PIECE)
    assert r.status_code == 422 and r.json()["detail"] == "Option is no longer available"


def test_unknown_option_or_category_is_422(customer):
    assert customer.post("/api/generations", json={**TWO_PIECE, "lapel": "nope"}).status_code == 422
    assert customer.post("/api/generations", json={**TWO_PIECE, "category": "nope"}).status_code == 422


def test_sport_jacket_needs_trousers(customer):
    r = customer.post("/api/generations", json={**TWO_PIECE, "category": "sport_jacket"})
    assert r.status_code == 422
    g = _generate(customer, category="sport_jacket", trousers="jeans_indigo")
    order = _order(customer, g["id"]).json()
    assert order["render"]["trousers"]["id"] == "jeans_indigo"


def test_other_users_generation_is_404(login, make_user):
    a, b = _two(make_user, login)
    gid = _generate(a)["id"]
    assert b.get(f"/api/generations/{gid}").status_code == 404
    assert b.post(f"/api/orders/quote?generation_id={gid}").status_code == 404
    assert _order(b, gid).status_code == 404
    _order(a, gid)
    assert b.get("/api/orders").json() == []


def test_orders_newest_first(customer):
    g = _generate(customer)
    _order(customer, g["id"], index=0)
    _order(customer, g["id"], index=2)
    assert [o["variation"]["index"] for o in customer.get("/api/orders").json()] == [2, 0]


def test_order_snapshot_survives_catalog_edit(admin, customer):
    g = _generate(customer)
    _order(customer, g["id"])
    admin.patch("/api/admin/fabrics/f3", json={"premium_cents": 99900})
    assert customer.get("/api/orders").json()[0]["quote"]["fabric_premium_cents"] == 32000


def test_generation_snapshots_price(admin, customer, db):
    admin.patch("/api/admin/settings", json={"generation_price_cents": 250})
    g = _generate(customer)
    assert g["charge_cents"] == 250
    assert db.get(Generation, g["id"]).charge_cents == 250


def test_generation_requires_login(client):
    assert client.post("/api/generations", json=TWO_PIECE).status_code == 401
    assert client.get("/api/wallet").status_code == 401
    assert client.get("/api/orders").status_code == 401

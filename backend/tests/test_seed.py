from app.models import Category, Fabric, Setting, User
from app.seed import seed


def test_seed_loads_catalog(db):
    seed(db)
    assert db.query(Fabric).count() == 9
    assert db.get(Category, "three_piece").base_price_cents == 149500
    assert db.get(Fabric, "f3").premium_cents == 32000
    assert db.get(Setting, "generation_price_cents").value == 100


def test_seed_is_idempotent_and_keeps_admin_edits(db):
    seed(db)
    db.get(Fabric, "f1").available = False
    db.commit()
    seed(db)
    assert db.query(Fabric).count() == 9
    assert db.get(Fabric, "f1").available is False


def test_admin_created_only_from_env(db):
    seed(db)
    assert db.query(User).filter_by(is_admin=True).count() == 0
    seed(db, admin_email="Owner@Atelier.test", admin_password="long-enough-pw")
    admin = db.query(User).filter_by(is_admin=True).one()
    assert admin.email == "owner@atelier.test"


def test_short_admin_password_rejected(db):
    import pytest
    with pytest.raises(ValueError):
        seed(db, admin_email="owner@atelier.test", admin_password="short")
    assert db.query(User).count() == 0

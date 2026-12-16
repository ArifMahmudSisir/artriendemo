from sqlalchemy import inspect

EXPECTED = {"users", "auth_sessions", "categories", "fabrics", "options", "prompt_templates",
            "settings", "photos", "generations", "orders"}


def test_migration_creates_all_tables(db):
    assert EXPECTED <= set(inspect(db.bind).get_table_names())


def test_order_is_unique_per_user_generation_variation(db):
    uniques = inspect(db.bind).get_unique_constraints("orders")
    assert any(set(u["column_names"]) == {"user_id", "generation_id", "variation_index"} for u in uniques)

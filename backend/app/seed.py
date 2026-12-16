"""Idempotent seed: inserts rows whose primary key is missing; never updates existing rows."""
from sqlalchemy.orm import Session

from . import data
from .auth import hash_password
from .config import settings
from .db import SessionLocal
from .models import Category, Fabric, Option, PromptTemplate, Setting, User


def _insert_missing(db: Session, model, key, rows):
    for pos, row in enumerate(rows):
        pk = key(row)
        if db.get(model, pk) is None:
            db.add(model(position=pos, **row) if hasattr(model, "position") else model(**row))


def seed(db: Session, admin_email: str | None = None, admin_password: str | None = None) -> None:
    if admin_email and admin_password and len(admin_password) < 8:
        raise ValueError("ADMIN_PASSWORD must be at least 8 characters")
    _insert_missing(db, Category, lambda r: r["id"], data.CATEGORIES)
    _insert_missing(db, Fabric, lambda r: r["id"], data.FABRICS)
    options = [{"group": g, **o} for g, items in data.OPTIONS.items() for o in items]
    _insert_missing(db, Option, lambda r: (r["group"], r["id"]), options)
    db.flush()
    for cat_id, template in data.PROMPT_TEMPLATES.items():
        if db.get(PromptTemplate, cat_id) is None:
            db.add(PromptTemplate(category_id=cat_id, template=template))
    for key, value in data.SETTINGS.items():
        if db.get(Setting, key) is None:
            db.add(Setting(key=key, value=value))
    if admin_email and admin_password:
        email = admin_email.strip().lower()
        if db.query(User).filter_by(email=email).first() is None:
            db.add(User(email=email, name="Admin", is_admin=True,
                        password_hash=hash_password(admin_password)))
    db.commit()


if __name__ == "__main__":
    with SessionLocal() as session:
        seed(session, settings.admin_email, settings.admin_password)
        session.commit()

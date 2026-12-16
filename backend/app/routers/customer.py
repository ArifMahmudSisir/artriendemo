"""Per-customer generations, wallet and orders. Every lookup is scoped to the
logged-in user; another user's rows answer 404 so their existence never leaks."""
import asyncio
import random
import uuid
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import data
from ..auth import current_user
from ..config import settings
from ..db import get_db
from ..models import Category, Fabric, Generation, Option, Order, Photo, Setting, User
from ..prompts import GenerationRequest, build_prompt
from ..serializers import fabric_out, option_out, order_out

router = APIRouter(prefix="/api", tags=["customer"])

FABRIC_GONE = "Fabric is no longer available"
OPTION_GONE = "Option is no longer available"


def _setting(db: Session, key: str):
    row = db.get(Setting, key)
    if row is None:
        return data.SETTINGS[key]
    return row.value


def _generation_out(gen: Generation) -> dict:
    return {
        "id": gen.id,
        "created_at": gen.created_at.timestamp(),
        "request": gen.request,
        "photo_url": f"/api/photos/{gen.photo_id}/file" if gen.photo_id else None,
        "variations": gen.variations,
        "charge_cents": gen.charge_cents,
        "credited": gen.credited_order_id is not None,
        "provider": gen.provider,
        "model": gen.model,
    }


def _own_generation(db: Session, user: User, generation_id: str) -> Generation:
    gen = db.get(Generation, generation_id)
    if gen is None or gen.user_id != user.id:
        raise HTTPException(404, "Generation not found")
    return gen


def _enabled_option(db: Session, group: str, option_id: str) -> Option:
    opt = db.get(Option, (group, option_id))
    if opt is None or not opt.enabled:
        raise HTTPException(422, OPTION_GONE)
    return opt


def _validate_request(db: Session, user: User, req: GenerationRequest) -> None:
    if db.get(Category, req.category) is None:
        raise HTTPException(422, f"Unknown category: {req.category}")
    fabric = db.get(Fabric, req.fabric_id)
    usable = fabric is not None and (
        (fabric.available and fabric.owner_id is None) or fabric.owner_id == user.id)
    if not usable:
        raise HTTPException(422, FABRIC_GONE)
    _enabled_option(db, "lapel", req.lapel)
    _enabled_option(db, "buttons", req.buttons)
    _enabled_option(db, "button_finish", req.button_finish)
    if req.category == "sport_jacket" and not req.trousers:
        raise HTTPException(422, "Choose trousers or jeans for a sport jacket.")
    if req.trousers:
        _enabled_option(db, "trousers", req.trousers)
    if req.photo_id is not None:
        photo = db.get(Photo, req.photo_id)
        if photo is None or photo.owner_id != user.id:
            raise HTTPException(404, "Photo not found")


@router.post("/generations")
async def create_generation(req: GenerationRequest, user: User = Depends(current_user),
                            db: Session = Depends(get_db)):
    _validate_request(db, user, req)
    n = _setting(db, "variations_per_generation")
    variations = [
        {"index": i, "seed": random.randint(1000, 9999), "prompt": build_prompt(db, req, scene), **scene}
        for i, scene in enumerate(data.VARIATION_SCENES[:n])
    ]
    gen = Generation(
        id=uuid.uuid4().hex[:10], user_id=user.id, request=req.model_dump(), photo_id=req.photo_id,
        fabric_id=req.fabric_id, variations=variations,
        charge_cents=_setting(db, "generation_price_cents"),
        provider=_setting(db, "ai_provider"), model=_setting(db, "openai_model"))
    # Nothing written yet: end the read transaction so the connection goes back to the
    # pool instead of being held across the (later: long) image-model call.
    db.rollback()
    # Simulated image-model latency; real OpenAI generation replaces this later.
    await asyncio.sleep(settings.ai_mock_delay_seconds)
    db.add(gen)
    db.commit()
    return _generation_out(gen)


@router.get("/generations/{generation_id}")
def get_generation(generation_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return _generation_out(_own_generation(db, user, generation_id))


def _uncredited_sum(db: Session, user: User) -> int:
    return int(db.scalar(
        select(func.coalesce(func.sum(Generation.charge_cents), 0))
        .where(Generation.user_id == user.id, Generation.credited_order_id.is_(None))))


@router.get("/wallet")
def wallet(user: User = Depends(current_user), db: Session = Depends(get_db)):
    count, total = db.execute(
        select(func.count(Generation.id), func.coalesce(func.sum(Generation.charge_cents), 0))
        .where(Generation.user_id == user.id)).one()
    credit = _uncredited_sum(db, user) if _setting(db, "credit_on_purchase") else 0
    return {"generations": count, "total_charged_cents": int(total), "credit_available_cents": credit}


def _prices(db: Session, gen: Generation) -> tuple[int, int]:
    category = db.get(Category, gen.request["category"])
    fabric = db.get(Fabric, gen.fabric_id)
    if category is None or fabric is None:
        raise HTTPException(422, "This design can no longer be priced")
    return category.base_price_cents, fabric.premium_cents


def _quote(base: int, premium: int, credit: int) -> dict:
    subtotal = base + premium
    return {"base_cents": base, "fabric_premium_cents": premium, "subtotal_cents": subtotal,
            "ai_credit_cents": credit, "total_cents": max(0, subtotal - credit)}


@router.post("/orders/quote")
def quote(generation_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Read-only preview: no locks and nothing is credited."""
    gen = _own_generation(db, user, generation_id)
    credit = _uncredited_sum(db, user) if _setting(db, "credit_on_purchase") else 0
    return _quote(*_prices(db, gen), credit)


class OrderIn(BaseModel):
    generation_id: str
    variation_index: int = Field(ge=0)
    fitting: Literal["in_store", "measurements", "home_visit"] = "in_store"


def _existing_order(db: Session, user: User, body: OrderIn) -> Order | None:
    return db.scalar(select(Order).where(
        Order.user_id == user.id, Order.generation_id == body.generation_id,
        Order.variation_index == body.variation_index))


def _render(db: Session, gen: Generation) -> dict:
    req = gen.request
    finish = db.get(Option, ("button_finish", req["button_finish"]))
    trousers = db.get(Option, ("trousers", req["trousers"])) if req.get("trousers") else None
    return {
        "fabric": fabric_out(db.get(Fabric, gen.fabric_id)),
        "finish_color": finish.color if finish else None,
        "trousers": option_out(trousers) if trousers else None,
        "category_name": db.get(Category, req["category"]).name,
    }


@router.post("/orders")
def create_order(body: OrderIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    gen = _own_generation(db, user, body.generation_id)
    if body.variation_index >= len(gen.variations):
        raise HTTPException(422, "Unknown variation.")
    existing = _existing_order(db, user, body)
    if existing is not None:
        return order_out(existing)

    base, premium = _prices(db, gen)
    # Lock this user's uncredited generations so two concurrent orders cannot both
    # claim them: the second waits, then re-checks the WHERE and sees none left.
    gens = db.scalars(
        select(Generation)
        .where(Generation.user_id == user.id, Generation.credited_order_id.is_(None))
        .order_by(Generation.id)
        .with_for_update()
        .execution_options(populate_existing=True)).all()
    credit = sum(g.charge_cents for g in gens) if _setting(db, "credit_on_purchase") else 0
    number = db.scalar(text("SELECT nextval('order_number_seq')"))
    order = Order(
        id=f"AT-{number}", user_id=user.id, generation_id=gen.id,
        variation_index=body.variation_index, fitting=body.fitting,
        quote=_quote(base, premium, credit), render=_render(db, gen),
        variation=gen.variations[body.variation_index], status="Awaiting fitting")
    db.add(order)
    try:
        db.flush()
        if credit:
            for g in gens:
                g.credited_order_id = order.id
        db.commit()
    except IntegrityError:
        # Same (user, generation, variation) ordered concurrently: return that order.
        db.rollback()
        existing = _existing_order(db, user, body)
        if existing is None:
            raise
        return order_out(existing)
    db.refresh(order)
    return order_out(order)


@router.get("/orders")
def list_orders(user: User = Depends(current_user), db: Session = Depends(get_db)):
    orders = db.scalars(select(Order).where(Order.user_id == user.id)
                        .order_by(Order.created_at.desc(), Order.id.desc())).unique().all()
    return [order_out(o) for o in orders]

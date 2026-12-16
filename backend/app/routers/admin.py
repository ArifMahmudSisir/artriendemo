"""Admin routes: fabrics, options, prompts, settings and stats."""
import uuid
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..auth import require_admin
from ..db import get_db
from ..models import Fabric, Generation, Option, Order, PromptTemplate, Setting
from ..prompts import PLACEHOLDERS, validate_template
from ..serializers import fabric_out, option_out, order_out

router = APIRouter(prefix="/api/admin", dependencies=[Depends(require_admin)], tags=["admin"])


class FabricIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    mill: str = Field(default="House", max_length=80)
    composition: str = Field(default="Wool", max_length=80)
    weight: str = Field(default="260 g", max_length=20)
    color: str = Field(pattern=r"^#[0-9a-fA-F]{6}$")
    pattern: Literal["solid", "pinstripe", "chalkstripe", "glencheck", "herringbone", "windowpane", "birdseye"]
    premium_cents: int = Field(default=0, ge=0, le=500_000)


class FabricPatch(BaseModel):
    available: Optional[bool] = None
    premium_cents: Optional[int] = Field(default=None, ge=0, le=500_000)


def _house_fabric(db: Session, fabric_id: str) -> Fabric:
    fabric = db.get(Fabric, fabric_id)
    if fabric is None or fabric.owner_id is not None:
        raise HTTPException(404, f"Unknown fabric: {fabric_id}")
    return fabric


@router.get("/fabrics")
def list_fabrics(db: Session = Depends(get_db)):
    rows = db.query(Fabric).filter(Fabric.owner_id.is_(None)).order_by(Fabric.position).all()
    return [fabric_out(f) for f in rows]


@router.post("/fabrics")
def add_fabric(body: FabricIn, db: Session = Depends(get_db)):
    position = (db.query(func.max(Fabric.position)).filter(Fabric.owner_id.is_(None)).scalar() or 0) + 1
    fabric = Fabric(id=f"f{uuid.uuid4().hex[:6]}", available=True, owner_id=None,
                    position=position, **body.model_dump())
    db.add(fabric)
    db.commit()
    return fabric_out(fabric)


@router.patch("/fabrics/{fabric_id}")
def patch_fabric(fabric_id: str, body: FabricPatch, db: Session = Depends(get_db)):
    fabric = _house_fabric(db, fabric_id)
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(fabric, k, v)
    db.commit()
    return fabric_out(fabric)


@router.delete("/fabrics/{fabric_id}")
def delete_fabric(fabric_id: str, db: Session = Depends(get_db)):
    fabric = _house_fabric(db, fabric_id)
    if db.query(Generation.id).filter(Generation.fabric_id == fabric_id).first():
        raise HTTPException(409, "Fabric is used by existing designs; hide it instead")
    db.delete(fabric)
    db.commit()
    return {"deleted": fabric_id}


@router.get("/options")
def list_options(db: Session = Depends(get_db)):
    out: dict[str, list] = {}
    for o in db.query(Option).order_by(Option.group, Option.position):
        out.setdefault(o.group, []).append(option_out(o))
    return out


@router.patch("/options/{group}/{option_id}")
def toggle_option(group: str, option_id: str, enabled: bool, db: Session = Depends(get_db)):
    opt = db.get(Option, (group, option_id))
    if opt is None:
        raise HTTPException(404, f"Unknown option: {group}/{option_id}")
    if not enabled and opt.enabled:
        still = db.query(Option).filter(Option.group == group, Option.enabled,
                                        Option.id != option_id).count()
        if still == 0:
            raise HTTPException(422, "Keep at least one option enabled in each group.")
    opt.enabled = enabled
    db.commit()
    return option_out(opt)


class PromptsIn(BaseModel):
    prompts: dict[str, str]


def _prompts_out(db: Session) -> dict:
    return {"prompts": {p.category_id: p.template for p in db.query(PromptTemplate)},
            "placeholders": PLACEHOLDERS}


@router.get("/prompts")
def get_prompts(db: Session = Depends(get_db)):
    return _prompts_out(db)


@router.put("/prompts")
def save_prompts(body: PromptsIn, db: Session = Depends(get_db)):
    rows = {}
    for cat, text in body.prompts.items():
        row = db.get(PromptTemplate, cat)
        if row is None:
            raise HTTPException(404, f"Unknown category: {cat}")
        validate_template(text, cat)
        rows[cat] = (row, text)
    for row, text in rows.values():
        row.template = text
    db.commit()
    return _prompts_out(db)


class SettingsIn(BaseModel):
    generation_price_cents: Optional[int] = Field(default=None, ge=0, le=2000)
    credit_on_purchase: Optional[bool] = None
    variations_per_generation: Optional[int] = Field(default=None, ge=1, le=4)


def _settings_out(db: Session) -> dict:
    return {s.key: s.value for s in db.query(Setting)}


@router.get("/settings")
def get_settings(db: Session = Depends(get_db)):
    return _settings_out(db)


@router.patch("/settings")
def patch_settings(body: SettingsIn, db: Session = Depends(get_db)):
    for k, v in body.model_dump(exclude_none=True).items():
        row = db.get(Setting, k)
        if row is None:
            db.add(Setting(key=k, value=v))
        else:
            row.value = v
    db.commit()
    return _settings_out(db)


@router.get("/stats")
def stats(db: Session = Depends(get_db)):
    gens, revenue, credited = db.query(
        func.count(Generation.id), func.coalesce(func.sum(Generation.charge_cents), 0),
        func.coalesce(func.sum(Generation.charge_cents).filter(Generation.credited_order_id.is_not(None)), 0),
    ).one()
    orders = db.query(Order).order_by(Order.created_at.desc()).all()
    order_revenue = sum(o.quote.get("total_cents", 0) for o in orders)
    recent = db.query(Generation).order_by(Generation.created_at.desc()).limit(10).all()
    return {
        "generations": gens,
        "ai_revenue_cents": int(revenue),
        "ai_credited_cents": int(credited),
        "orders": len(orders),
        "order_revenue_cents": order_revenue,
        "conversion": round(len(orders) / gens * 100, 1) if gens else 0.0,
        "recent_generations": [
            {"id": g.id, "category": g.request.get("category"), "fabric_id": g.fabric_id,
             "charge_cents": g.charge_cents, "credited": g.credited_order_id is not None,
             "created_at": g.created_at.timestamp(),
             "prompt": g.variations[0]["prompt"] if g.variations else None}
            for g in recent],
        "orders_list": [order_out(o) for o in orders],
    }

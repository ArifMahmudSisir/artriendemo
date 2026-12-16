"""Shared response shapes for fabrics and orders."""
from .models import Fabric, Option, Order


def fabric_out(fabric: Fabric) -> dict:
    d = {
        "id": fabric.id, "name": fabric.name, "mill": fabric.mill,
        "composition": fabric.composition, "weight": fabric.weight, "color": fabric.color,
        "pattern": fabric.pattern, "premium_cents": fabric.premium_cents,
        "available": fabric.available,
    }
    if fabric.owner_id is not None:
        d["image_url"] = f"/api/fabrics/{fabric.id}/image"
        d["custom"] = True
    return d


def order_out(order: Order) -> dict:
    gen = order.generation
    return {
        "id": order.id,
        "created_at": order.created_at.timestamp(),
        "customer": {"name": order.user.name, "email": order.user.email},
        "fitting": order.fitting,
        "generation_id": order.generation_id,
        "variation": order.variation,
        "request": gen.request,
        "photo_url": f"/api/photos/{gen.photo_id}/file" if gen.photo_id else None,
        "quote": order.quote,
        "render": order.render,
        "status": order.status,
    }


def option_out(o: Option) -> dict:
    d = {"id": o.id, "name": o.name, "enabled": o.enabled}
    for k in ("note", "color", "kind"):
        if getattr(o, k) is not None:
            d[k] = getattr(o, k)
    return d

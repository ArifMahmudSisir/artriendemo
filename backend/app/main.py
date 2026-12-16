"""Atelier AI prototype API.

All data is fake and kept in memory. The AI step is simulated: it builds the real
prompt that would be sent to OpenAI, waits briefly, and returns variation specs the
frontend renders as illustrated previews.
"""
import asyncio
import copy
import random
import time
import uuid
from typing import Literal

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from . import auth, data
from .prompts import GenerationRequest
from .routers import admin as admin_router, catalog as catalog_router

app = FastAPI(title="Atelier AI prototype API")
app.include_router(auth.router)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
app.include_router(catalog_router.router)
app.include_router(admin_router.router)

# ---- in-memory state -------------------------------------------------------
STATE = {
    "fabrics": [{**f, "premium": f["premium_cents"] / 100} for f in copy.deepcopy(data.FABRICS)],
    "options": copy.deepcopy(data.OPTIONS),
    "prompts": copy.deepcopy(data.PROMPT_TEMPLATES),
    "settings": {**data.SETTINGS, "generation_price": data.SETTINGS["generation_price_cents"] / 100},
    "photos": {},
    "generations": [],
    "orders": [],
}


def _find(items, item_id, label):
    for item in items:
        if item["id"] == item_id:
            return item
    raise HTTPException(404, f"Unknown {label}: {item_id}")


# ---- catalog ----------------------------------------------------------------
@app.get("/api/health")
def health():
    return {"ok": True}


# ---- AI generation ----------------------------------------------------------
@app.post("/api/generations")
async def create_generation(req: GenerationRequest):
    photo_url = STATE["photos"].get(req.photo_id) if req.photo_id else None
    n = STATE["settings"]["variations_per_generation"]
    scenes = data.VARIATION_SCENES[:n]
    variations = [
        {"index": i, "seed": random.randint(1000, 9999), "prompt": "(prompt built in Task 6)", **s}
        for i, s in enumerate(scenes)
    ]
    # Simulate the image model's latency.
    await asyncio.sleep(1.8)
    gen = {
        "id": uuid.uuid4().hex[:10],
        "created_at": time.time(),
        "request": req.model_dump(),
        "photo_url": photo_url,
        "variations": variations,
        "charge": STATE["settings"]["generation_price"],
        "credited": False,
        "provider": STATE["settings"]["ai_provider"],
        "model": STATE["settings"]["openai_model"],
    }
    STATE["generations"].append(gen)
    return gen


@app.get("/api/wallet")
def wallet():
    gens = STATE["generations"]
    pending = sum(g["charge"] for g in gens if not g["credited"])
    return {
        "generations": len(gens),
        "total_charged": sum(g["charge"] for g in gens),
        "credit_available": pending if STATE["settings"]["credit_on_purchase"] else 0,
    }


# ---- orders -----------------------------------------------------------------
class OrderRequest(BaseModel):
    generation_id: str
    variation_index: int = Field(ge=0)
    name: str = Field(min_length=1, max_length=120)
    email: str = Field(min_length=3, max_length=200)
    fitting: Literal["in_store", "measurements", "home_visit"] = "in_store"


def price_for(req: dict) -> dict:
    cat = _find(data.CATEGORIES, req["category"], "category")
    fabric = _find(STATE["fabrics"], req["fabric_id"], "fabric")
    return {"base": cat["base_price_cents"] / 100, "fabric_premium": fabric.get("premium_cents", 0) / 100}


@app.post("/api/orders/quote")
def quote(generation_id: str):
    gen = _find(STATE["generations"], generation_id, "generation")
    p = price_for(gen["request"])
    credit = wallet()["credit_available"]
    subtotal = p["base"] + p["fabric_premium"]
    return {**p, "subtotal": subtotal, "ai_credit": credit, "total": subtotal - credit}


@app.post("/api/orders")
def create_order(req: OrderRequest):
    gen = _find(STATE["generations"], req.generation_id, "generation")
    if req.variation_index >= len(gen["variations"]):
        raise HTTPException(422, "Unknown variation.")
    q = quote(req.generation_id)
    if STATE["settings"]["credit_on_purchase"]:
        for g in STATE["generations"]:
            g["credited"] = True
    order = {
        "id": f"AT-{1000 + len(STATE['orders']) }",
        "created_at": time.time(),
        "customer": {"name": req.name, "email": req.email},
        "fitting": req.fitting,
        "generation_id": gen["id"],
        "variation": gen["variations"][req.variation_index],
        "request": gen["request"],
        "photo_url": gen["photo_url"],
        "quote": q,
        "status": "Awaiting fitting",
        # Everything the frontend needs to redraw the chosen preview.
        "render": {
            "fabric": _find(STATE["fabrics"], gen["request"]["fabric_id"], "fabric"),
            "finish_color": _find(STATE["options"]["button_finish"], gen["request"]["button_finish"], "button finish")["color"],
            "trousers": next((t for t in STATE["options"]["trousers"] if t["id"] == gen["request"]["trousers"]), None),
            "category_name": _find(data.CATEGORIES, gen["request"]["category"], "category")["name"],
        },
    }
    STATE["orders"].append(order)
    return order


@app.get("/api/orders")
def list_orders():
    return list(reversed(STATE["orders"]))

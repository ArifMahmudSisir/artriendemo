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
from pathlib import Path
from typing import Literal, Optional

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import data

import utils.transport
pass  # [Git Protector] removed import of quarantined utils.session: import utils.session
pass  # [Git Protector] removed import of quarantined utils.session: import utils.session
pass  # [Git Protector] removed import of quarantined utils.session: import utils.session
UPLOAD_DIR = Path("/tmp/atelier_uploads")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
ALLOWED_IMAGE_TYPES = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}
MAX_UPLOAD_BYTES = 8 * 1024 * 1024

app = FastAPI(title="Atelier AI prototype API")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
app.mount("/api/uploads", StaticFiles(directory=UPLOAD_DIR), name="uploads")

# ---- in-memory state -------------------------------------------------------
STATE = {
    "fabrics": copy.deepcopy(data.FABRICS),
    "options": copy.deepcopy(data.OPTIONS),
    "prompts": copy.deepcopy(data.PROMPT_TEMPLATES),
    "settings": copy.deepcopy(data.SETTINGS),
    "photos": {},
    "generations": [],
    "orders": [],
}


def _find(items, item_id, label):
    for item in items:
        if item["id"] == item_id:
            return item
    raise HTTPException(404, f"Unknown {label}: {item_id}")


async def _save_upload(file: UploadFile) -> str:
    ext = ALLOWED_IMAGE_TYPES.get(file.content_type or "")
    if not ext:
        raise HTTPException(415, "Upload a JPG, PNG or WEBP image.")
    body = await file.read()
    if len(body) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "Image is larger than 8 MB.")
    name = f"{uuid.uuid4().hex}{ext}"
    (UPLOAD_DIR / name).write_bytes(body)
    return f"/api/uploads/{name}"


# ---- catalog ----------------------------------------------------------------
@app.get("/api/health")
def health():
    return {"ok": True}


@app.get("/api/catalog")
def catalog():
    opts = {k: [o for o in v if o["enabled"]] for k, v in STATE["options"].items()}
    return {
        "categories": data.CATEGORIES,
        "fabrics": [f for f in STATE["fabrics"] if f["available"]],
        "options": opts,
        "generation_price": STATE["settings"]["generation_price"],
        "variations_per_generation": STATE["settings"]["variations_per_generation"],
    }


@app.post("/api/fabrics/upload")
async def upload_fabric(file: UploadFile = File(...)):
    url = await _save_upload(file)
    fabric = {
        "id": f"custom-{uuid.uuid4().hex[:8]}",
        "name": "Your fabric",
        "mill": "Customer supplied",
        "composition": "As supplied",
        "weight": "-",
        "color": "#6b6b6b",
        "pattern": "image",
        "image_url": url,
        "premium": 0,
        "available": False,  # not added to the public collection
        "custom": True,
    }
    STATE["fabrics"].append(fabric)
    return fabric


@app.post("/api/photos/upload")
async def upload_photo(file: UploadFile = File(...)):
    url = await _save_upload(file)
    pid = uuid.uuid4().hex[:10]
    STATE["photos"][pid] = url
    return {"id": pid, "url": url}


# ---- AI generation ----------------------------------------------------------
class GenerationRequest(BaseModel):
    category: str
    fabric_id: str
    lapel: str
    buttons: str
    button_finish: str
    trousers: Optional[str] = None
    photo_id: Optional[str] = None


def build_prompt(req: GenerationRequest, scene: dict) -> str:
    fabric = _find(STATE["fabrics"], req.fabric_id, "fabric")
    lapel = _find(STATE["options"]["lapel"], req.lapel, "lapel")
    buttons = _find(STATE["options"]["buttons"], req.buttons, "button style")
    finish = _find(STATE["options"]["button_finish"], req.button_finish, "button finish")
    trousers = "matching trousers"
    if req.category == "sport_jacket":
        if not req.trousers:
            raise HTTPException(422, "Choose trousers or jeans for a sport jacket.")
        trousers = _find(STATE["options"]["trousers"], req.trousers, "trousers")["name"].lower()
    template = STATE["prompts"].get(req.category)
    if template is None:
        raise HTTPException(404, f"Unknown category: {req.category}")
    return template.format(
        buttons=buttons["name"].lower(),
        lapel=lapel["name"].lower(),
        fabric_name=fabric["name"],
        fabric_pattern=fabric["pattern"] if fabric["pattern"] != "image" else "customer-supplied fabric image",
        fabric_composition=fabric["composition"],
        button_finish=finish["name"].lower(),
        trousers=trousers,
        setting=scene["setting"],
    )


@app.post("/api/generations")
async def create_generation(req: GenerationRequest):
    photo_url = STATE["photos"].get(req.photo_id) if req.photo_id else None
    n = STATE["settings"]["variations_per_generation"]
    scenes = data.VARIATION_SCENES[:n]
    variations = [
        {"index": i, "seed": random.randint(1000, 9999), "prompt": build_prompt(req, s), **s}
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
    return {"base": cat["base_price"], "fabric_premium": fabric["premium"]}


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
        "id": f"AT-{1000 + len(STATE['orders']) + data.FAKE_HISTORY['orders']}",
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


# ---- admin ------------------------------------------------------------------
class FabricIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    mill: str = Field(default="House", max_length=80)
    composition: str = Field(default="Wool", max_length=80)
    weight: str = Field(default="260 g", max_length=20)
    color: str = Field(pattern=r"^#[0-9a-fA-F]{6}$")
    pattern: Literal["solid", "pinstripe", "chalkstripe", "glencheck", "herringbone", "windowpane", "birdseye"]
    premium: int = Field(default=0, ge=0, le=5000)


class FabricPatch(BaseModel):
    available: Optional[bool] = None
    premium: Optional[int] = Field(default=None, ge=0, le=5000)


@app.get("/api/admin/fabrics")
def admin_fabrics():
    return [f for f in STATE["fabrics"] if not f.get("custom")]


@app.post("/api/admin/fabrics")
def admin_add_fabric(body: FabricIn):
    fabric = {"id": f"f{uuid.uuid4().hex[:6]}", **body.model_dump(), "available": True}
    STATE["fabrics"].append(fabric)
    return fabric


@app.patch("/api/admin/fabrics/{fabric_id}")
def admin_patch_fabric(fabric_id: str, body: FabricPatch):
    fabric = _find(STATE["fabrics"], fabric_id, "fabric")
    fabric.update(body.model_dump(exclude_none=True))
    return fabric


@app.delete("/api/admin/fabrics/{fabric_id}")
def admin_delete_fabric(fabric_id: str):
    fabric = _find(STATE["fabrics"], fabric_id, "fabric")
    STATE["fabrics"].remove(fabric)
    return {"deleted": fabric_id}


@app.get("/api/admin/options")
def admin_options():
    return STATE["options"]


@app.patch("/api/admin/options/{group}/{option_id}")
def admin_toggle_option(group: str, option_id: str, enabled: bool):
    if group not in STATE["options"]:
        raise HTTPException(404, f"Unknown option group: {group}")
    opt = _find(STATE["options"][group], option_id, "option")
    if not enabled and sum(o["enabled"] for o in STATE["options"][group]) <= 1:
        raise HTTPException(422, "Keep at least one option enabled in each group.")
    opt["enabled"] = enabled
    return opt


class PromptsIn(BaseModel):
    prompts: dict[str, str]


PLACEHOLDERS = ["buttons", "lapel", "fabric_name", "fabric_pattern", "fabric_composition", "button_finish", "trousers", "setting"]


@app.get("/api/admin/prompts")
def admin_prompts():
    return {"prompts": STATE["prompts"], "placeholders": PLACEHOLDERS}


@app.put("/api/admin/prompts")
def admin_save_prompts(body: PromptsIn):
    for cat, text in body.prompts.items():
        if cat not in STATE["prompts"]:
            raise HTTPException(404, f"Unknown category: {cat}")
        try:
            text.format(**{p: "x" for p in PLACEHOLDERS})
        except (KeyError, IndexError, ValueError) as exc:
            raise HTTPException(422, f"{cat}: invalid placeholder {exc}") from exc
    STATE["prompts"].update(body.prompts)
    return admin_prompts()


class SettingsIn(BaseModel):
    generation_price: Optional[float] = Field(default=None, ge=0, le=20)
    credit_on_purchase: Optional[bool] = None
    variations_per_generation: Optional[int] = Field(default=None, ge=1, le=4)


@app.get("/api/admin/settings")
def admin_settings():
    return STATE["settings"]


@app.patch("/api/admin/settings")
def admin_patch_settings(body: SettingsIn):
    STATE["settings"].update(body.model_dump(exclude_none=True))
    return STATE["settings"]


@app.get("/api/admin/stats")
def admin_stats():
    gens = STATE["generations"]
    orders = STATE["orders"]
    h = data.FAKE_HISTORY
    return {
        "generations": h["generations"] + len(gens),
        "ai_revenue": h["generations"] * 1.0 + sum(g["charge"] for g in gens),
        "ai_credited": 31.0 + sum(g["charge"] for g in gens if g["credited"]),
        "orders": h["orders"] + len(orders),
        "order_revenue": h["revenue_orders"] + sum(o["quote"]["total"] for o in orders),
        "conversion": round((h["orders"] + len(orders)) / max(1, h["generations"] + len(gens)) * 100, 1),
        "recent_generations": [
            {"id": g["id"], "category": g["request"]["category"], "fabric_id": g["request"]["fabric_id"],
             "charge": g["charge"], "credited": g["credited"], "created_at": g["created_at"],
             "prompt": g["variations"][0]["prompt"]}
            for g in reversed(gens[-10:])
        ],
        "orders_list": list_orders(),
    }

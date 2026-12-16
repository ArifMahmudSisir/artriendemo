"""Prompt templates: placeholder validation and prompt building."""
from string import Formatter
from typing import Optional

from fastapi import HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from .models import Fabric, Option, PromptTemplate

PLACEHOLDERS = ["buttons", "lapel", "fabric_name", "fabric_pattern", "fabric_composition",
                "button_finish", "trousers", "setting"]


class GenerationRequest(BaseModel):
    category: str
    fabric_id: str
    lapel: str
    buttons: str
    button_finish: str
    trousers: Optional[str] = None
    photo_id: Optional[str] = None


def validate_template(text: str, category: str = "") -> None:
    """Allow only plain `{name}` fields for known placeholders: no attribute or
    index access, conversions or format specs."""
    try:
        fields = list(Formatter().parse(text))
    except ValueError as exc:
        raise HTTPException(422, f"{category}: invalid placeholder {exc}") from exc
    for _, name, spec, conversion in fields:
        if name is None:
            continue
        if name not in PLACEHOLDERS or spec or conversion:
            raise HTTPException(422, f"{category}: invalid placeholder {name}")


def _option(db: Session, group: str, option_id: str, label: str) -> Option:
    opt = db.get(Option, (group, option_id))
    if opt is None:
        raise HTTPException(404, f"Unknown {label}: {option_id}")
    return opt


def build_prompt(db: Session, request: GenerationRequest, scene: dict) -> str:
    fabric = db.get(Fabric, request.fabric_id)
    if fabric is None:
        raise HTTPException(404, f"Unknown fabric: {request.fabric_id}")
    lapel = _option(db, "lapel", request.lapel, "lapel")
    buttons = _option(db, "buttons", request.buttons, "button style")
    finish = _option(db, "button_finish", request.button_finish, "button finish")
    trousers = "matching trousers"
    if request.category == "sport_jacket":
        if not request.trousers:
            raise HTTPException(422, "Choose trousers or jeans for a sport jacket.")
        trousers = _option(db, "trousers", request.trousers, "trousers").name.lower()
    template = db.get(PromptTemplate, request.category)
    if template is None:
        raise HTTPException(404, f"Unknown category: {request.category}")
    validate_template(template.template, request.category)
    return template.template.format(
        buttons=buttons.name.lower(),
        lapel=lapel.name.lower(),
        fabric_name=fabric.name,
        fabric_pattern=fabric.pattern if fabric.pattern != "image" else "customer-supplied fabric image",
        fabric_composition=fabric.composition,
        button_finish=finish.name.lower(),
        trousers=trousers,
        setting=scene["setting"],
    )

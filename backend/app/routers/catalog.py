"""Public catalog, uploads and private file routes."""
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from ..auth import current_user
from ..db import get_db
from ..models import Category, Fabric, Option, Photo, Setting, User
from ..serializers import fabric_out, option_out
from ..storage import file_response, save_image

router = APIRouter(prefix="/api")


@router.get("/catalog")
def catalog(db: Session = Depends(get_db)):
    options: dict[str, list] = {}
    for o in db.query(Option).filter(Option.enabled).order_by(Option.group, Option.position):
        options.setdefault(o.group, []).append(option_out(o))
    fabrics = (db.query(Fabric).filter(Fabric.available, Fabric.owner_id.is_(None))
               .order_by(Fabric.position).all())
    return {
        "categories": [
            {"id": c.id, "name": c.name, "tagline": c.tagline,
             "base_price_cents": c.base_price_cents, "pieces": c.pieces}
            for c in db.query(Category).order_by(Category.position)],
        "fabrics": [fabric_out(f) for f in fabrics],
        "options": options,
        "generation_price_cents": db.get(Setting, "generation_price_cents").value,
        "variations_per_generation": db.get(Setting, "variations_per_generation").value,
    }


@router.post("/photos/upload")
def upload_photo(file: UploadFile = File(...), user: User = Depends(current_user),
                 db: Session = Depends(get_db)):
    path = save_image(file, "photo")
    photo = Photo(id=uuid.uuid4().hex[:10], owner_id=user.id, path=path)
    db.add(photo)
    db.commit()
    return {"id": photo.id, "url": f"/api/photos/{photo.id}/file"}


@router.get("/photos/{photo_id}/file")
def photo_file(photo_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    photo = db.get(Photo, photo_id)
    if photo is None or photo.owner_id != user.id:
        raise HTTPException(404, "Photo not found")
    return file_response(photo.path)


@router.post("/fabrics/upload")
def upload_fabric(file: UploadFile = File(...), user: User = Depends(current_user),
                  db: Session = Depends(get_db)):
    path = save_image(file, "fabric")
    fabric = Fabric(
        id=f"custom-{uuid.uuid4().hex[:8]}", name="Your fabric", mill="Customer supplied",
        composition="As supplied", weight="-", color="#6b6b6b", pattern="image",
        premium_cents=0, available=False, owner_id=user.id, image_path=path, position=10_000)
    db.add(fabric)
    db.commit()
    return fabric_out(fabric)


@router.get("/fabrics/{fabric_id}/image")
def fabric_image(fabric_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    fabric = db.get(Fabric, fabric_id)
    if fabric is None or fabric.owner_id != user.id or not fabric.image_path:
        raise HTTPException(404, "Fabric not found")
    return file_response(fabric.image_path)

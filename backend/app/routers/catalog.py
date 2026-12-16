"""Upload and private file routes (catalog GET moves here in Task 5)."""
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from ..auth import current_user
from ..db import get_db
from ..models import Fabric, Photo, User
from ..storage import file_response, save_image

router = APIRouter(prefix="/api")


def _fabric_dict(f: Fabric) -> dict:
    d = {
        "id": f.id, "name": f.name, "mill": f.mill, "composition": f.composition,
        "weight": f.weight, "color": f.color, "pattern": f.pattern,
        "premium_cents": f.premium_cents, "available": f.available, "owner_id": f.owner_id,
    }
    if f.image_path:
        d["image_url"] = f"/api/fabrics/{f.id}/image"
    if f.owner_id is not None:
        d["custom"] = True
    return d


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
    return _fabric_dict(fabric)


@router.get("/fabrics/{fabric_id}/image")
def fabric_image(fabric_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    fabric = db.get(Fabric, fabric_id)
    if fabric is None or fabric.owner_id != user.id or not fabric.image_path:
        raise HTTPException(404, "Fabric not found")
    return file_response(fabric.image_path)

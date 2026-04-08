from io import BytesIO
from typing import Annotated

import cloudinary
import cloudinary.uploader
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from app.config import get_settings
from app.deps import get_current_user
from app.models import User

router = APIRouter(prefix="/upload", tags=["upload"])
settings = get_settings()


def _ensure_cloudinary() -> None:
    if not settings.cloudinary_cloud_name or not settings.cloudinary_api_key or not settings.cloudinary_api_secret:
        raise HTTPException(
            status_code=503,
            detail="Cloudinary is not configured. Set CLOUDINARY_CLOUD_NAME, CLOUDINARY_API_KEY, CLOUDINARY_API_SECRET.",
        )
    cloudinary.config(
        cloud_name=settings.cloudinary_cloud_name,
        api_key=settings.cloudinary_api_key,
        api_secret=settings.cloudinary_api_secret,
    )


@router.post("/image")
async def upload_image(
    _user: Annotated[User, Depends(get_current_user)],
    file: UploadFile = File(...),
):
    """Upload an image to Cloudinary. Returns `{ \"url\": \"...\" }` for use in property `images` array."""
    _ensure_cloudinary()
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="File must be an image")

    data = await file.read()
    if len(data) > 10 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Image too large (max 10MB)")

    result = cloudinary.uploader.upload(
        BytesIO(data),
        folder="propertyhub",
        resource_type="image",
    )
    url = result.get("secure_url") or result.get("url")
    if not url:
        raise HTTPException(status_code=500, detail="Upload failed")
    return {"url": url}

import math
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.deps import get_current_user, require_roles
from app.ids import new_id
from app.models import Enquiry, EnquiryStatus, Property, PropertyStatus, User, UserRole
from app.serializers import enquiry_to_dict

router = APIRouter(prefix="/enquiries", tags=["enquiries"])


class EnquiryCreate(BaseModel):
    propertyId: str
    message: str = Field(min_length=10)


@router.get("")
async def list_enquiries(
    db: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(require_roles(UserRole.ADMIN))],
    status: str | None = None,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
):
    skip = (page - 1) * limit
    conditions = []
    if status:
        try:
            conditions.append(Enquiry.status == EnquiryStatus(status))
        except ValueError as e:
            raise HTTPException(status_code=400, detail="Invalid status") from e

    count_stmt = select(func.count()).select_from(Enquiry)
    list_stmt = (
        select(Enquiry)
        .options(
            selectinload(Enquiry.buyer),
            selectinload(Enquiry.property).selectinload(Property.images),
        )
        .order_by(Enquiry.created_at.desc())
        .offset(skip)
        .limit(limit)
    )
    if conditions:
        wh = and_(*conditions)
        count_stmt = count_stmt.where(wh)
        list_stmt = list_stmt.where(wh)

    total = (await db.execute(count_stmt)).scalar_one()
    rows = (await db.execute(list_stmt)).scalars().unique().all()

    return {
        "enquiries": [enquiry_to_dict(e, property_images_limit=1) for e in rows],
        "pagination": {
            "page": page,
            "limit": limit,
            "total": total,
            "pages": math.ceil(total / limit) if limit else 0,
        },
    }


@router.post("")
async def create_enquiry(
    body: EnquiryCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    user: Annotated[User, Depends(require_roles(UserRole.BUYER))],
):
    result = await db.execute(select(Property).where(Property.id == body.propertyId))
    prop = result.scalar_one_or_none()
    if not prop or prop.status != PropertyStatus.APPROVED:
        raise HTTPException(status_code=404, detail="Property not available")

    enq = Enquiry(
        id=new_id(),
        message=body.message,
        buyer_id=user.id,
        property_id=body.propertyId,
    )
    db.add(enq)
    await db.flush()
    result = await db.execute(
        select(Enquiry)
        .where(Enquiry.id == enq.id)
        .options(
            selectinload(Enquiry.buyer),
            selectinload(Enquiry.property).selectinload(Property.images),
        )
    )
    enq = result.scalar_one()
    return enquiry_to_dict(enq, property_images_limit=None)


class EnquiryUpdate(BaseModel):
    status: EnquiryStatus


@router.put("/{enquiry_id}")
async def update_enquiry(
    enquiry_id: str,
    body: EnquiryUpdate,
    db: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(require_roles(UserRole.ADMIN))],
):
    result = await db.execute(select(Enquiry).where(Enquiry.id == enquiry_id))
    enq = result.scalar_one_or_none()
    if not enq:
        raise HTTPException(status_code=404, detail="Enquiry not found")
    enq.status = body.status
    await db.flush()
    return {
        "id": enq.id,
        "message": enq.message,
        "status": enq.status.value,
        "createdAt": enq.created_at.isoformat() if enq.created_at else None,
        "updatedAt": enq.updated_at.isoformat() if enq.updated_at else None,
    }

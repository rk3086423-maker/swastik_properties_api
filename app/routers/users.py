import math
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.deps import require_roles
from app.models import Enquiry, Property, User, UserRole
from app.serializers import user_admin_dict

router = APIRouter(prefix="/users", tags=["users"])


class UserUpdate(BaseModel):
    active: bool


@router.get("")
async def list_users(
    db: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(require_roles(UserRole.ADMIN))],
    role: str | None = None,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
):
    skip = (page - 1) * limit
    conditions = []
    if role:
        try:
            conditions.append(User.role == UserRole(role))
        except ValueError as e:
            raise HTTPException(status_code=400, detail="Invalid role") from e

    count_stmt = select(func.count()).select_from(User)
    list_stmt = (
        select(User).order_by(User.created_at.desc()).offset(skip).limit(limit)
    )
    if conditions:
        from sqlalchemy import and_

        wh = and_(*conditions)
        count_stmt = count_stmt.where(wh)
        list_stmt = list_stmt.where(wh)

    total = (await db.execute(count_stmt)).scalar_one()
    users = (await db.execute(list_stmt)).scalars().all()

    out = []
    for u in users:
        pc = await db.scalar(
            select(func.count()).select_from(Property).where(Property.seller_id == u.id)
        )
        ec = await db.scalar(
            select(func.count()).select_from(Enquiry).where(Enquiry.buyer_id == u.id)
        )
        out.append(user_admin_dict(u, properties_count=pc or 0, enquiries_count=ec or 0))

    return {
        "users": out,
        "pagination": {
            "page": page,
            "limit": limit,
            "total": total,
            "pages": math.ceil(total / limit) if limit else 0,
        },
    }


@router.put("/{user_id}")
async def update_user(
    user_id: str,
    body: UserUpdate,
    db: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(require_roles(UserRole.ADMIN))],
):
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user.active = body.active
    await db.flush()
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "phone": user.phone,
        "role": user.role.value,
        "active": user.active,
    }

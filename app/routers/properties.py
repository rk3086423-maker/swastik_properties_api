import math
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import and_, delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.deps import get_current_user, require_roles
from app.ids import new_id
from app.models import (
    Facilities,
    Furnishing,
    Property,
    PropertyImage,
    PropertyStatus,
    PropertyType,
    User,
    UserRole,
)
from app.serializers import property_to_dict

router = APIRouter(prefix="/properties", tags=["properties"])


class FurnishingIn(BaseModel):
    wardrobeCount: int = 0
    waterPurifier: bool = False
    fans: int = 0
    exhaustFans: int = 0
    lights: int = 0
    modularKitchen: bool = False
    chimney: bool = False
    ac: int = 0
    beds: int = 0
    diningTable: bool = False
    geyser: bool = False
    microwave: bool = False
    fridge: bool = False
    sofa: bool = False
    stove: bool = False
    tv: bool = False
    washingMachine: bool = False


class FacilitiesIn(BaseModel):
    coveredParking: int = 0
    openParking: int = 0
    cornerProperty: bool = False
    gatedSociety: bool = False
    vastuCompliant: bool = False
    powerBackup: bool = False
    pipedGas: bool = False


class PropertyCreate(BaseModel):
    title: str = Field(min_length=5)
    price: float = Field(gt=0)
    propertyType: PropertyType
    bhk: int = Field(ge=0, le=10)
    location: str = Field(min_length=2)
    address: str = Field(min_length=5)
    areaSqft: float = Field(gt=0)
    facing: str | None = None
    propertyAge: str | None = None
    description: str = Field(min_length=20)
    images: list[str] | None = None
    furnishing: FurnishingIn | None = None
    facilities: FacilitiesIn | None = None


def _parse_status(s: str | None) -> PropertyStatus | None:
    if not s or s == "all":
        return None
    try:
        return PropertyStatus(s)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid status") from None


def _parse_pt(s: str | None) -> PropertyType | None:
    if not s or s == "all":
        return None
    try:
        return PropertyType(s)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid propertyType") from None


@router.get("")
async def list_properties(
    db: Annotated[AsyncSession, Depends(get_db)],
    status_q: str | None = Query(None, alias="status"),
    propertyType: str | None = None,
    location: str | None = None,
    minPrice: str | None = None,
    maxPrice: str | None = None,
    bhk: str | None = None,
    sellerId: str | None = None,
    page: int = Query(1, ge=1),
    limit: int = Query(12, ge=1, le=100),
):
    skip = (page - 1) * limit
    conditions = []

    st = status_q
    if st == "all":
        pass
    elif st:
        ps = _parse_status(st)
        if ps:
            conditions.append(Property.status == ps)
    else:
        conditions.append(Property.status == PropertyStatus.APPROVED)

    pt = _parse_pt(propertyType)
    if pt:
        conditions.append(Property.property_type == pt)

    if location:
        conditions.append(Property.location.ilike(f"%{location}%"))

    if minPrice:
        conditions.append(Property.price >= float(minPrice))
    if maxPrice:
        conditions.append(Property.price <= float(maxPrice))

    if bhk and bhk != "all":
        conditions.append(Property.bhk == int(bhk))

    if sellerId:
        conditions.append(Property.seller_id == sellerId)

    count_stmt = select(func.count()).select_from(Property)
    list_stmt = (
        select(Property)
        .options(
            selectinload(Property.images),
            selectinload(Property.seller),
            selectinload(Property.furnishing),
            selectinload(Property.facilities),
        )
        .order_by(Property.created_at.desc())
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
        "properties": [property_to_dict(p) for p in rows],
        "pagination": {
            "page": page,
            "limit": limit,
            "total": total,
            "pages": math.ceil(total / limit) if limit else 0,
        },
    }


@router.post("")
async def create_property(
    body: PropertyCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    user: Annotated[User, Depends(require_roles(UserRole.SELLER))],
):
    pid = new_id()
    prop = Property(
        id=pid,
        title=body.title,
        price=body.price,
        property_type=body.propertyType,
        bhk=body.bhk,
        location=body.location,
        address=body.address,
        area_sqft=body.areaSqft,
        facing=body.facing,
        property_age=body.propertyAge,
        description=body.description,
        seller_id=user.id,
        status=PropertyStatus.PENDING,
    )
    db.add(prop)

    for url in body.images or []:
        db.add(PropertyImage(id=new_id(), image_url=url, property_id=pid))

    if body.propertyType != PropertyType.LAND and body.furnishing:
        f = body.furnishing
        db.add(
            Furnishing(
                id=new_id(),
                property_id=pid,
                wardrobe_count=f.wardrobeCount,
                water_purifier=f.waterPurifier,
                fans=f.fans,
                exhaust_fans=f.exhaustFans,
                lights=f.lights,
                modular_kitchen=f.modularKitchen,
                chimney=f.chimney,
                ac=f.ac,
                beds=f.beds,
                dining_table=f.diningTable,
                geyser=f.geyser,
                microwave=f.microwave,
                fridge=f.fridge,
                sofa=f.sofa,
                stove=f.stove,
                tv=f.tv,
                washing_machine=f.washingMachine,
            )
        )

    if body.propertyType != PropertyType.LAND and body.facilities:
        fac = body.facilities
        db.add(
            Facilities(
                id=new_id(),
                property_id=pid,
                covered_parking=fac.coveredParking,
                open_parking=fac.openParking,
                corner_property=fac.cornerProperty,
                gated_society=fac.gatedSociety,
                vastu_compliant=fac.vastuCompliant,
                power_backup=fac.powerBackup,
                piped_gas=fac.pipedGas,
            )
        )

    await db.flush()
    result = await db.execute(
        select(Property)
        .where(Property.id == pid)
        .options(
            selectinload(Property.images),
            selectinload(Property.furnishing),
            selectinload(Property.facilities),
            selectinload(Property.seller),
        )
    )
    prop = result.scalar_one()
    return property_to_dict(prop)


@router.get("/{property_id}")
async def get_property(property_id: str, db: Annotated[AsyncSession, Depends(get_db)]):
    result = await db.execute(
        select(Property)
        .where(Property.id == property_id)
        .options(
            selectinload(Property.images),
            selectinload(Property.furnishing),
            selectinload(Property.facilities),
            selectinload(Property.seller),
        )
    )
    prop = result.scalar_one_or_none()
    if not prop:
        raise HTTPException(status_code=404, detail="Property not found")
    return property_to_dict(prop)


class PropertyUpdate(BaseModel):
    title: str | None = None
    price: float | None = None
    propertyType: PropertyType | None = None
    bhk: int | None = None
    location: str | None = None
    address: str | None = None
    areaSqft: float | None = None
    facing: str | None = None
    propertyAge: str | None = None
    description: str | None = None
    status: PropertyStatus | None = None


@router.put("/{property_id}")
async def update_property(
    property_id: str,
    body: PropertyUpdate,
    db: Annotated[AsyncSession, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
):
    result = await db.execute(select(Property).where(Property.id == property_id))
    prop = result.scalar_one_or_none()
    if not prop:
        raise HTTPException(status_code=404, detail="Property not found")
    if user.role != UserRole.ADMIN and prop.seller_id != user.id:
        raise HTTPException(status_code=403, detail="Forbidden")

    if body.title is not None:
        prop.title = body.title
    if body.price is not None:
        prop.price = body.price
    if body.propertyType is not None:
        prop.property_type = body.propertyType
    if body.bhk is not None:
        prop.bhk = body.bhk
    if body.location is not None:
        prop.location = body.location
    if body.address is not None:
        prop.address = body.address
    if body.areaSqft is not None:
        prop.area_sqft = body.areaSqft
    if body.facing is not None:
        prop.facing = body.facing
    if body.propertyAge is not None:
        prop.property_age = body.propertyAge
    if body.description is not None:
        prop.description = body.description
    if body.status is not None:
        prop.status = body.status

    await db.flush()
    return {
        "id": prop.id,
        "title": prop.title,
        "price": prop.price,
        "propertyType": prop.property_type.value,
        "bhk": prop.bhk,
        "location": prop.location,
        "address": prop.address,
        "areaSqft": prop.area_sqft,
        "facing": prop.facing,
        "propertyAge": prop.property_age,
        "description": prop.description,
        "status": prop.status.value,
    }


@router.delete("/{property_id}")
async def delete_property(
    property_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
):
    result = await db.execute(select(Property).where(Property.id == property_id))
    prop = result.scalar_one_or_none()
    if not prop:
        raise HTTPException(status_code=404, detail="Property not found")
    if user.role != UserRole.ADMIN and prop.seller_id != user.id:
        raise HTTPException(status_code=403, detail="Forbidden")

    await db.execute(delete(Property).where(Property.id == property_id))
    return {"message": "Property deleted successfully"}

from app.models import (
    Enquiry,
    Facilities,
    Furnishing,
    Property,
    PropertyImage,
    User,
)


def user_brief(u: User) -> dict:
    return {"id": u.id, "name": u.name, "phone": u.phone}


def image_to_dict(img: PropertyImage) -> dict:
    return {"id": img.id, "imageUrl": img.image_url}


def furnishing_to_dict(f: Furnishing) -> dict:
    return {
        "wardrobeCount": f.wardrobe_count,
        "waterPurifier": f.water_purifier,
        "fans": f.fans,
        "exhaustFans": f.exhaust_fans,
        "lights": f.lights,
        "modularKitchen": f.modular_kitchen,
        "chimney": f.chimney,
        "ac": f.ac,
        "beds": f.beds,
        "diningTable": f.dining_table,
        "geyser": f.geyser,
        "microwave": f.microwave,
        "fridge": f.fridge,
        "sofa": f.sofa,
        "stove": f.stove,
        "tv": f.tv,
        "washingMachine": f.washing_machine,
    }


def facilities_to_dict(f: Facilities) -> dict:
    return {
        "coveredParking": f.covered_parking,
        "openParking": f.open_parking,
        "cornerProperty": f.corner_property,
        "gatedSociety": f.gated_society,
        "vastuCompliant": f.vastu_compliant,
        "powerBackup": f.power_backup,
        "pipedGas": f.piped_gas,
    }


def property_to_dict(p: Property) -> dict:
    out: dict = {
        "id": p.id,
        "title": p.title,
        "price": p.price,
        "propertyType": p.property_type.value,
        "bhk": p.bhk,
        "location": p.location,
        "address": p.address,
        "areaSqft": p.area_sqft,
        "facing": p.facing,
        "overlooking": p.overlooking,
        "propertyAge": p.property_age,
        "description": p.description,
        "status": p.status.value,
        "sellerId": p.seller_id,
        "createdAt": p.created_at.isoformat() if p.created_at else None,
        "updatedAt": p.updated_at.isoformat() if p.updated_at else None,
        "images": [image_to_dict(i) for i in (p.images or [])],
        "furnishing": furnishing_to_dict(p.furnishing) if p.furnishing else None,
        "facilities": facilities_to_dict(p.facilities) if p.facilities else None,
    }
    if p.seller:
        out["seller"] = user_brief(p.seller)
    return out


def user_admin_dict(u: User, *, properties_count: int = 0, enquiries_count: int = 0) -> dict:
    return {
        "id": u.id,
        "name": u.name,
        "email": u.email,
        "phone": u.phone,
        "role": u.role.value,
        "active": u.active,
        "createdAt": u.created_at.isoformat() if u.created_at else None,
        "_count": {
            "properties": properties_count,
            "enquiries": enquiries_count,
        },
    }


def enquiry_to_dict(e: Enquiry, *, property_images_limit: int | None = 1) -> dict:
    prop = e.property
    prop_dict: dict = {
        "id": prop.id,
        "title": prop.title,
        "location": prop.location,
        "images": [],
    }
    if prop.images:
        imgs = prop.images[: property_images_limit or len(prop.images)]
        prop_dict["images"] = [{"imageUrl": i.image_url} for i in imgs]

    return {
        "id": e.id,
        "message": e.message,
        "status": e.status.value,
        "createdAt": e.created_at.isoformat() if e.created_at else None,
        "updatedAt": e.updated_at.isoformat() if e.updated_at else None,
        "buyer": {
            "id": e.buyer.id,
            "name": e.buyer.name,
            "email": e.buyer.email,
            "phone": e.buyer.phone,
        },
        "property": prop_dict,
    }

import enum
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, Enum, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

if TYPE_CHECKING:
    pass


class Base(DeclarativeBase):
    pass


class UserRole(str, enum.Enum):
    ADMIN = "ADMIN"
    SELLER = "SELLER"
    BUYER = "BUYER"


class PropertyStatus(str, enum.Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    SOLD = "SOLD"


class EnquiryStatus(str, enum.Enum):
    NEW = "NEW"
    CONTACTED = "CONTACTED"
    CLOSED = "CLOSED"


class PropertyType(str, enum.Enum):
    FLAT = "FLAT"
    HOUSE = "HOUSE"
    LAND = "LAND"


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password: Mapped[str] = mapped_column(String(255))
    phone: Mapped[str | None] = mapped_column(String(64), nullable=True)
    role: Mapped[UserRole] = mapped_column(Enum(UserRole), default=UserRole.BUYER)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    properties: Mapped[list["Property"]] = relationship(back_populates="seller")
    enquiries: Mapped[list["Enquiry"]] = relationship(back_populates="buyer")


class Property(Base):
    __tablename__ = "properties"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    title: Mapped[str] = mapped_column(String(500))
    price: Mapped[float] = mapped_column(Float)
    property_type: Mapped[PropertyType] = mapped_column(Enum(PropertyType), default=PropertyType.FLAT)
    bhk: Mapped[int] = mapped_column(Integer, default=0)
    location: Mapped[str] = mapped_column(String(500))
    address: Mapped[str] = mapped_column(Text)
    area_sqft: Mapped[float] = mapped_column(Float)
    facing: Mapped[str | None] = mapped_column(String(128), nullable=True)
    overlooking: Mapped[str | None] = mapped_column(String(255), nullable=True)
    property_age: Mapped[str | None] = mapped_column(String(128), nullable=True)
    description: Mapped[str] = mapped_column(Text)
    status: Mapped[PropertyStatus] = mapped_column(Enum(PropertyStatus), default=PropertyStatus.PENDING)
    seller_id: Mapped[str] = mapped_column(String(32), ForeignKey("users.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    seller: Mapped["User"] = relationship(back_populates="properties")
    images: Mapped[list["PropertyImage"]] = relationship(back_populates="property", cascade="all, delete-orphan")
    furnishing: Mapped["Furnishing | None"] = relationship(
        back_populates="property", uselist=False, cascade="all, delete-orphan"
    )
    facilities: Mapped["Facilities | None"] = relationship(
        back_populates="property", uselist=False, cascade="all, delete-orphan"
    )
    enquiries: Mapped[list["Enquiry"]] = relationship(back_populates="property")


class PropertyImage(Base):
    __tablename__ = "property_images"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    image_url: Mapped[str] = mapped_column(Text)
    property_id: Mapped[str] = mapped_column(String(32), ForeignKey("properties.id", ondelete="CASCADE"), index=True)

    property: Mapped["Property"] = relationship(back_populates="images")


class Furnishing(Base):
    __tablename__ = "furnishings"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    wardrobe_count: Mapped[int] = mapped_column(Integer, default=0)
    water_purifier: Mapped[bool] = mapped_column(Boolean, default=False)
    fans: Mapped[int] = mapped_column(Integer, default=0)
    exhaust_fans: Mapped[int] = mapped_column(Integer, default=0)
    lights: Mapped[int] = mapped_column(Integer, default=0)
    modular_kitchen: Mapped[bool] = mapped_column(Boolean, default=False)
    chimney: Mapped[bool] = mapped_column(Boolean, default=False)
    ac: Mapped[int] = mapped_column(Integer, default=0)
    beds: Mapped[int] = mapped_column(Integer, default=0)
    dining_table: Mapped[bool] = mapped_column(Boolean, default=False)
    geyser: Mapped[bool] = mapped_column(Boolean, default=False)
    microwave: Mapped[bool] = mapped_column(Boolean, default=False)
    fridge: Mapped[bool] = mapped_column(Boolean, default=False)
    sofa: Mapped[bool] = mapped_column(Boolean, default=False)
    stove: Mapped[bool] = mapped_column(Boolean, default=False)
    tv: Mapped[bool] = mapped_column(Boolean, default=False)
    washing_machine: Mapped[bool] = mapped_column(Boolean, default=False)
    property_id: Mapped[str] = mapped_column(String(32), ForeignKey("properties.id", ondelete="CASCADE"), unique=True)

    property: Mapped["Property"] = relationship(back_populates="furnishing")


class Facilities(Base):
    __tablename__ = "facilities"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    covered_parking: Mapped[int] = mapped_column(Integer, default=0)
    open_parking: Mapped[int] = mapped_column(Integer, default=0)
    corner_property: Mapped[bool] = mapped_column(Boolean, default=False)
    gated_society: Mapped[bool] = mapped_column(Boolean, default=False)
    vastu_compliant: Mapped[bool] = mapped_column(Boolean, default=False)
    power_backup: Mapped[bool] = mapped_column(Boolean, default=False)
    piped_gas: Mapped[bool] = mapped_column(Boolean, default=False)
    property_id: Mapped[str] = mapped_column(String(32), ForeignKey("properties.id", ondelete="CASCADE"), unique=True)

    property: Mapped["Property"] = relationship(back_populates="facilities")


class Enquiry(Base):
    __tablename__ = "enquiries"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    message: Mapped[str] = mapped_column(Text)
    status: Mapped[EnquiryStatus] = mapped_column(Enum(EnquiryStatus), default=EnquiryStatus.NEW)
    buyer_id: Mapped[str] = mapped_column(String(32), ForeignKey("users.id", ondelete="CASCADE"), index=True)
    property_id: Mapped[str] = mapped_column(String(32), ForeignKey("properties.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    buyer: Mapped["User"] = relationship(back_populates="enquiries")
    property: Mapped["Property"] = relationship(back_populates="enquiries")

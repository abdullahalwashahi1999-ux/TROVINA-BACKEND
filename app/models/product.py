import uuid
from sqlalchemy import Column, String, Integer, Numeric, Boolean, ForeignKey, DateTime, SmallInteger, ARRAY, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base


class Product(Base):
    __tablename__ = "products"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name_ar = Column(String(150), nullable=False)
    name_en = Column(String(150), nullable=False)
    origin_country = Column(String(80))
    variety = Column(String(100))
    process = Column(String(100))
    altitude_meters = Column(Integer)
    intensity = Column(SmallInteger)
    sca_score = Column(SmallInteger)
    roast_level = Column(String(80))
    tasting_notes = Column(ARRAY(String))
    description_ar = Column(Text)
    description_en = Column(Text)
    image_url = Column(Text)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    variants = relationship("ProductVariant", back_populates="product", cascade="all, delete-orphan")


class ProductVariant(Base):
    __tablename__ = "product_variants"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    product_id = Column(UUID(as_uuid=True), ForeignKey("products.id", ondelete="CASCADE"), nullable=False)
    weight_grams = Column(Integer, nullable=False)
    sku = Column(String(50), unique=True, nullable=False)
    price = Column(Numeric(10, 3), nullable=False)
    cost_price = Column(Numeric(10, 3))
    stock_quantity = Column(Integer, default=0)
    reorder_threshold = Column(Integer, default=5)
    is_active = Column(Boolean, default=True)

    product = relationship("Product", back_populates="variants")


class InventoryMovement(Base):
    __tablename__ = "inventory_movements"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    product_variant_id = Column(UUID(as_uuid=True), ForeignKey("product_variants.id"), nullable=False)
    change_qty = Column(Integer, nullable=False)
    reason = Column(String(50), nullable=False)
    reference_order_id = Column(UUID(as_uuid=True), nullable=True)
    created_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

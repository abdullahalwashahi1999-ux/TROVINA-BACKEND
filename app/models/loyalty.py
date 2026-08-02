import uuid
from sqlalchemy import Column, String, Integer, Numeric, ForeignKey, DateTime, Boolean
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base


class LoyaltyTier(Base):
    __tablename__ = "loyalty_tiers"
    id = Column(Integer, primary_key=True)
    name = Column(String(50), nullable=False)
    min_points = Column(Integer, nullable=False)
    points_multiplier = Column(Numeric(4, 2), nullable=False, default=1.0)
    perks = Column(JSONB, nullable=True)
    is_editable = Column(Boolean, default=True)


class LoyaltyLedger(Base):
    __tablename__ = "loyalty_ledger"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    customer_id = Column(UUID(as_uuid=True), ForeignKey("customers.id"), nullable=False)
    points_change = Column(Integer, nullable=False)
    reason = Column(String(50), nullable=False)  # order|redeem|referral|bonus|signup
    order_id = Column(UUID(as_uuid=True), ForeignKey("orders.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class Reward(Base):
    __tablename__ = "rewards"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(150), nullable=False)
    points_required = Column(Integer, nullable=False)
    discount_type = Column(String(20), nullable=False)  # fixed|percent
    discount_value = Column(Numeric(10, 3), nullable=False)
    is_active = Column(Boolean, default=True)

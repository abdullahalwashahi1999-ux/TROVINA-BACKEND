import uuid
from datetime import datetime
from pydantic import BaseModel, Field


class OrderItemCreate(BaseModel):
    product_variant_id: uuid.UUID
    quantity: int = Field(gt=0)


class OrderCreateRequest(BaseModel):
    customer_name: str = Field(min_length=2, max_length=150)
    phone: str = Field(min_length=8, max_length=20)
    delivery_address: str | None = None
    items: list[OrderItemCreate]


class OrderItemResponse(BaseModel):
    product_name: str
    weight_grams: int
    quantity: int
    unit_price: float

    model_config = {"from_attributes": True}


class OrderResponse(BaseModel):
    id: uuid.UUID
    order_number: str
    status: str
    subtotal: float
    discount_amount: float
    total: float
    payment_status: str
    created_at: datetime
    customer_name: str
    customer_phone: str
    items: list[OrderItemResponse]

    model_config = {"from_attributes": True}


class OrderStatusUpdate(BaseModel):
    status: str = Field(description="received | processing | ready | shipped | delivered | cancelled")

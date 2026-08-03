import uuid
import random
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.database import get_db
from app.api.deps import require_role
from app.models.user import User, Customer, Role
from app.models.product import ProductVariant, Product, InventoryMovement
from app.models.order import Order, OrderItem
from app.models.loyalty import LoyaltyLedger
from app.core.security import hash_password
from app.schemas.order_schema import (
    OrderCreateRequest, OrderResponse, OrderItemResponse, OrderStatusUpdate
)

router = APIRouter(prefix="/api/v1/orders", tags=["Orders"])
VALID_STATUSES = ["received", "processing", "ready", "shipped", "delivered", "cancelled"]


def _get_or_create_customer(db: Session, phone: str, full_name: str) -> Customer:
    """يبحث عن عميل بنفس الهاتف، ولو ما موجود ينشئ حساب عميل جديد تلقائيًا (Guest Checkout)."""
    digits = "".join(ch for ch in phone if ch.isdigit())
    user = db.query(User).filter(User.phone == digits).first()
    if user:
        customer = db.query(Customer).filter(Customer.user_id == user.id).first()
        if customer:
            return customer

    customer_role = db.query(Role).filter(Role.name == "customer").first()
    if not user:
        user = User(
            id=uuid.uuid4(),
            full_name=full_name,
            phone=digits,
            password_hash=hash_password(str(uuid.uuid4())),  # كلمة مرور عشوائية، يقدر يعيد تعيينها لاحقًا
            role_id=customer_role.id,
        )
        db.add(user)
        db.flush()

    customer = Customer(id=uuid.uuid4(), user_id=user.id, loyalty_points=0)
    db.add(customer)
    db.flush()
    return customer


def _order_to_response(order: Order, db: Session) -> OrderResponse:
    user = db.query(User).join(Customer, Customer.user_id == User.id).filter(Customer.id == order.customer_id).first()
    items_out = []
    for item in order.items:
        variant = db.query(ProductVariant).filter(ProductVariant.id == item.product_variant_id).first()
        product = db.query(Product).filter(Product.id == variant.product_id).first() if variant else None
        items_out.append(OrderItemResponse(
            product_name=product.name_ar if product else "منتج محذوف",
            weight_grams=variant.weight_grams if variant else 0,
            quantity=item.quantity,
            unit_price=float(item.unit_price),
        ))
    return OrderResponse(
        id=order.id, order_number=order.order_number, status=order.status,
        subtotal=float(order.subtotal), discount_amount=float(order.discount_amount),
        total=float(order.total), payment_status=order.payment_status,
        created_at=order.created_at,
        customer_name=user.full_name if user else "غير معروف",
        customer_phone=user.phone if user else "",
        items=items_out,
    )


@router.post("", response_model=OrderResponse, status_code=201)
def create_order(payload: OrderCreateRequest, db: Session = Depends(get_db)):
    """إنشاء طلب جديد من الموقع العام (بدون تسجيل دخول مسبق - Guest Checkout)."""
    if not payload.items:
        raise HTTPException(status_code=400, detail="لا يمكن إنشاء طلب فارغ")

    customer = _get_or_create_customer(db, payload.phone, payload.customer_name)

    subtotal = 0.0
    order_items = []
    for item in payload.items:
        variant = db.query(ProductVariant).filter(ProductVariant.id == item.product_variant_id).first()
        if not variant or not variant.is_active:
            raise HTTPException(status_code=404, detail=f"منتج غير موجود: {item.product_variant_id}")
        if variant.stock_quantity < item.quantity:
            raise HTTPException(status_code=400, detail=f"الكمية غير متوفرة بالمخزون لـ {variant.sku}")
        line_total = float(variant.price) * item.quantity
        subtotal += line_total
        order_items.append((variant, item.quantity))

    # خصم الولاء حسب مستوى العميل الحالي (نفس منطق مستويات loyalty_tiers)
    discount_percent = 0
    if customer.loyalty_points >= 250:
        discount_percent = 10
    elif customer.loyalty_points >= 100:
        discount_percent = 5
    discount_amount = subtotal * (discount_percent / 100)
    total = subtotal - discount_amount

    order_number = "TRV-" + "".join(random.choices("0123456789", k=5))
    new_order = Order(
        id=uuid.uuid4(), order_number=order_number, customer_id=customer.id,
        status="received", delivery_address=payload.delivery_address,
        subtotal=subtotal, discount_amount=discount_amount, delivery_fee=0,
        total=total, payment_status="pending", payment_method="cod",
    )
    db.add(new_order)
    db.flush()

    for variant, qty in order_items:
        db.add(OrderItem(
            id=uuid.uuid4(), order_id=new_order.id, product_variant_id=variant.id,
            quantity=qty, unit_price=variant.price,
        ))
        variant.stock_quantity -= qty
        db.add(InventoryMovement(
            id=uuid.uuid4(), product_variant_id=variant.id, change_qty=-qty,
            reason="order", reference_order_id=new_order.id,
        ))

    # إضافة نقاط الولاء (نقطة لكل ريال مدفوع تقريبًا)
    points_earned = int(total)
    customer.loyalty_points += points_earned
    db.add(LoyaltyLedger(
        id=uuid.uuid4(), customer_id=customer.id, points_change=points_earned,
        reason="order", order_id=new_order.id,
    ))

    db.commit()
    db.refresh(new_order)
    return _order_to_response(new_order, db)


@router.get("/track/{order_number}", response_model=OrderResponse)
def track_order(order_number: str, db: Session = Depends(get_db)):
    """تتبع طلب برقمه (متاح للجميع بدون تسجيل دخول، مثل صفحات التتبع العادية)."""
    order = db.query(Order).filter(Order.order_number == order_number).first()
    if not order:
        raise HTTPException(status_code=404, detail="رقم الطلب غير موجود")
    return _order_to_response(order, db)


# ============ Owner-only endpoints ============

owner_router = APIRouter(
    prefix="/api/v1/owner/orders", tags=["Owner Orders"],
    dependencies=[Depends(require_role("owner", "employee"))],
)


@owner_router.get("", response_model=list[OrderResponse])
def list_orders(status: str | None = None, db: Session = Depends(get_db)):
    query = db.query(Order).order_by(Order.created_at.desc())
    if status:
        query = query.filter(Order.status == status)
    orders = query.limit(200).all()
    return [_order_to_response(o, db) for o in orders]


@owner_router.patch("/{order_id}/status", response_model=OrderResponse)
def update_order_status(order_id: uuid.UUID, payload: OrderStatusUpdate, db: Session = Depends(get_db)):
    if payload.status not in VALID_STATUSES:
        raise HTTPException(status_code=400, detail=f"حالة غير صحيحة. القيم المسموحة: {VALID_STATUSES}")
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="الطلب غير موجود")
    order.status = payload.status
    db.commit()
    db.refresh(order)
    return _order_to_response(order, db)

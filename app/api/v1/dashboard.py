"""
لوحة تحكم المالك: مبيعات، أرباح، عدد الطلبات والعملاء، المنتجات الأكثر مبيعًا، تنبيهات المخزون.
كل هذا Endpoint محمي بـ require_role("owner") فقط — الموظف والعميل يحصلون على 403 حتى لو عرفوا الرابط.
"""
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.api.deps import require_role
from app.models.order import Order, OrderItem, Expense
from app.models.product import Product, ProductVariant
from app.models.user import Customer

router = APIRouter(
    prefix="/api/v1/owner/dashboard",
    tags=["Owner Dashboard"],
    dependencies=[Depends(require_role("owner"))],
)


def _sales_between(db: Session, start: datetime, end: datetime) -> float:
    total = (
        db.query(func.coalesce(func.sum(Order.total), 0))
        .filter(Order.payment_status == "paid", Order.created_at >= start, Order.created_at < end)
        .scalar()
    )
    return float(total)


def _expenses_between(db: Session, start: datetime, end: datetime) -> float:
    total = (
        db.query(func.coalesce(func.sum(Expense.amount), 0))
        .filter(Expense.expense_date >= start, Expense.expense_date < end)
        .scalar()
    )
    return float(total)


@router.get("/summary")
def dashboard_summary(db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    week_start = today_start - timedelta(days=today_start.weekday())
    month_start = today_start.replace(day=1)

    sales_today = _sales_between(db, today_start, now)
    sales_week = _sales_between(db, week_start, now)
    sales_month = _sales_between(db, month_start, now)
    expenses_month = _expenses_between(db, month_start, now)

    # الربح الصافي التقريبي للشهر = المبيعات - (تكلفة البضاعة المباعة + المصاريف التشغيلية)
    cogs_month = (
        db.query(func.coalesce(func.sum(OrderItem.quantity * ProductVariant.cost_price), 0))
        .join(ProductVariant, ProductVariant.id == OrderItem.product_variant_id)
        .join(Order, Order.id == OrderItem.order_id)
        .filter(Order.payment_status == "paid", Order.created_at >= month_start, Order.created_at < now)
        .scalar()
    )
    net_profit_month = sales_month - float(cogs_month) - expenses_month

    orders_count_month = (
        db.query(func.count(Order.id))
        .filter(Order.created_at >= month_start, Order.created_at < now)
        .scalar()
    )

    customers_count = db.query(func.count(Customer.id)).scalar()

    top_products = (
        db.query(
            Product.name_ar,
            func.sum(OrderItem.quantity).label("total_qty"),
        )
        .join(ProductVariant, ProductVariant.product_id == Product.id)
        .join(OrderItem, OrderItem.product_variant_id == ProductVariant.id)
        .join(Order, Order.id == OrderItem.order_id)
        .filter(Order.payment_status == "paid")
        .group_by(Product.name_ar)
        .order_by(func.sum(OrderItem.quantity).desc())
        .limit(5)
        .all()
    )

    low_stock = (
        db.query(ProductVariant.sku, ProductVariant.stock_quantity, ProductVariant.reorder_threshold)
        .filter(ProductVariant.stock_quantity <= ProductVariant.reorder_threshold, ProductVariant.is_active == True)  # noqa: E712
        .all()
    )

    alerts = []
    for sku, qty, threshold in low_stock:
        alerts.append({
            "type": "low_stock",
            "message": f"المخزون منخفض للمنتج {sku}: متبقي {qty} (الحد الأدنى {threshold})",
        })

    return {
        "sales": {
            "today": round(sales_today, 3),
            "this_week": round(sales_week, 3),
            "this_month": round(sales_month, 3),
        },
        "net_profit_this_month": round(net_profit_month, 3),
        "orders_this_month": orders_count_month,
        "total_customers": customers_count,
        "top_selling_products": [
            {"name": name, "quantity_sold": int(qty)} for name, qty in top_products
        ],
        "inventory_alerts": alerts,
    }

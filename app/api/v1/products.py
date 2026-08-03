from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.product import Product, ProductVariant

router = APIRouter(prefix="/api/v1/products", tags=["Products (Public)"])


@router.get("")
def list_products(db: Session = Depends(get_db)):
    """قائمة عامة بكل المنتجات والأوزان المتاحة — يستخدمها الموقع العام مباشرة، بدون تسجيل دخول."""
    products = db.query(Product).filter(Product.is_active == True).all()  # noqa: E712
    result = []
    for p in products:
        variants = db.query(ProductVariant).filter(
            ProductVariant.product_id == p.id, ProductVariant.is_active == True  # noqa: E712
        ).order_by(ProductVariant.weight_grams).all()
        result.append({
            "id": str(p.id),
            "name_ar": p.name_ar,
            "name_en": p.name_en,
            "origin_country": p.origin_country,
            "variety": p.variety,
            "process": p.process,
            "altitude_meters": p.altitude_meters,
            "intensity": p.intensity,
            "sca_score": p.sca_score,
            "roast_level": p.roast_level,
            "tasting_notes": p.tasting_notes or [],
            "variants": [
                {"id": str(v.id), "weight_grams": v.weight_grams, "price": float(v.price), "stock_quantity": v.stock_quantity}
                for v in variants
            ],
        })
    return result

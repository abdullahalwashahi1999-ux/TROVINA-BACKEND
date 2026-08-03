from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.config import settings

# استيراد كل النماذج هنا يضمن تسجيلها بمحرك SQLAlchemy قبل أي طلب،
# حتى تُحل العلاقات بين الجداول (مثل Customer -> LoyaltyTier) بدون أخطاء.
from app.models import user as _user_models  # noqa: F401
from app.models import product as _product_models  # noqa: F401
from app.models import order as _order_models  # noqa: F401
from app.models import loyalty as _loyalty_models  # noqa: F401

from app.api.v1 import auth, dashboard, orders, products
from app.api.v1.auth import limiter

app = FastAPI(
    title="Coffee Roastery Management System API",
    version="1.0.0",
    description="نظام إدارة محمصة قهوة — متجر إلكتروني + لوحة تحكم + برنامج ولاء",
)

# Rate limiting (حماية من هجمات Brute Force على تسجيل الدخول)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# CORS: فقط الدومينات المصرّح بها من .env
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(dashboard.router)
app.include_router(orders.router)
app.include_router(orders.owner_router)
app.include_router(products.router)


@app.get("/api/v1/health", tags=["System"])
def health_check():
    return {"status": "ok", "environment": settings.APP_ENV}

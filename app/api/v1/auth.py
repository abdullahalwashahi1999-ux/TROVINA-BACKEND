import uuid
import random
import string
from fastapi import APIRouter, Depends, HTTPException, status, Request
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User, Role, Customer
from app.schemas.auth_schema import (
    RegisterRequest, LoginRequest, TokenResponse, RefreshRequest, UserResponse
)
from app.core.security import (
    hash_password, verify_password, create_access_token, create_refresh_token, decode_token
)
from app.api.deps import get_current_user

router = APIRouter(prefix="/api/v1/auth", tags=["Auth"])
limiter = Limiter(key_func=get_remote_address)


def _generate_referral_code() -> str:
    return "TRV-" + "".join(random.choices(string.ascii_uppercase + string.digits, k=6))


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit("5/minute")
def register(request: Request, payload: RegisterRequest, db: Session = Depends(get_db)):
    existing = db.query(User).filter(User.phone == payload.phone).first()
    if existing:
        raise HTTPException(status_code=400, detail="رقم الهاتف مسجّل بالفعل")

    customer_role = db.query(Role).filter(Role.name == "customer").first()
    if not customer_role:
        raise HTTPException(status_code=500, detail="إعداد الأدوار غير مكتمل بقاعدة البيانات")

    new_user = User(
        id=uuid.uuid4(),
        full_name=payload.full_name,
        phone=payload.phone,
        email=payload.email,
        password_hash=hash_password(payload.password),
        preferred_language=payload.preferred_language,
        role_id=customer_role.id,
    )
    db.add(new_user)
    db.flush()  # للحصول على new_user.id قبل الـ commit

    new_customer = Customer(
        id=uuid.uuid4(),
        user_id=new_user.id,
        referral_code=_generate_referral_code(),
        loyalty_points=0,
    )
    db.add(new_customer)
    db.commit()

    access = create_access_token(subject=str(new_user.id), role="customer")
    refresh = create_refresh_token(subject=str(new_user.id))
    return TokenResponse(access_token=access, refresh_token=refresh)


@router.post("/login", response_model=TokenResponse)
@limiter.limit("10/minute")
def login(request: Request, payload: LoginRequest, db: Session = Depends(get_db)):
    digits = "".join(ch for ch in payload.phone if ch.isdigit())
    user = db.query(User).filter(User.phone == digits).first()

    # رسالة خطأ عامة (لا نفصح إذا الرقم موجود أو كلمة المرور خاطئة، لمنع تخمين الحسابات)
    invalid_creds = HTTPException(status_code=401, detail="رقم الهاتف أو كلمة المرور غير صحيحة")

    if not user or not verify_password(payload.password, user.password_hash):
        raise invalid_creds
    if not user.is_active:
        raise HTTPException(status_code=403, detail="هذا الحساب معطّل، تواصل مع الدعم")

    access = create_access_token(subject=str(user.id), role=user.role.name)
    refresh = create_refresh_token(subject=str(user.id))
    return TokenResponse(access_token=access, refresh_token=refresh)


@router.post("/refresh", response_model=TokenResponse)
def refresh_token(payload: RefreshRequest, db: Session = Depends(get_db)):
    data = decode_token(payload.refresh_token)
    if not data or data.get("type") != "refresh":
        raise HTTPException(status_code=401, detail="Refresh Token غير صالح")

    user = db.query(User).filter(User.id == data["sub"]).first()
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="المستخدم غير موجود أو غير مفعّل")

    access = create_access_token(subject=str(user.id), role=user.role.name)
    new_refresh = create_refresh_token(subject=str(user.id))
    return TokenResponse(access_token=access, refresh_token=new_refresh)


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    return UserResponse(
        id=current_user.id,
        full_name=current_user.full_name,
        phone=current_user.phone,
        email=current_user.email,
        role=current_user.role.name,
        preferred_language=current_user.preferred_language,
    )

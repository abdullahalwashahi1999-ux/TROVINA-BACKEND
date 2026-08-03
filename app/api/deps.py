"""
Dependencies مشتركة: استخراج المستخدم الحالي من JWT، والتحقق من الصلاحيات (RBAC).
هذا هو خط الدفاع الحقيقي — وليس إخفاء الأزرار بالواجهة فقط.
"""
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from app.database import get_db
from app.core.security import decode_token
from app.models.user import User

bearer_scheme = HTTPBearer()


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="بيانات الدخول غير صالحة أو منتهية",
        headers={"WWW-Authenticate": "Bearer"},
    )
    token = credentials.credentials
    payload = decode_token(token)
    if payload is None or payload.get("type") != "access":
        raise credentials_exception

    user_id = payload.get("sub")
    user = db.query(User).filter(User.id == user_id, User.is_active == True).first()  # noqa: E712
    if user is None:
        raise credentials_exception
    return user


def require_role(*allowed_roles: str):
    """
    استخدام: @router.get(...), dependencies=[Depends(require_role("owner"))]
    يمنع أي مستخدم دوره غير مصرّح له، حتى لو استدعى الرابط مباشرة.
    """
    def role_checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role.name not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="ليست لديك صلاحية للوصول لهذا المورد",
            )
        return current_user
    return role_checker

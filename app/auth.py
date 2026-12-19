from passlib.context import CryptContext
from fastapi.security import OAuth2PasswordBearer
from datetime import datetime, timedelta, timezone
import jwt
from fastapi import Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.models.users import User as UserModel
from app.config import SECRET_KEY, ALGORITHM
from app.db_depends import get_async_db
from loguru import logger
from app.cache import cache_get_user, cache_set_user
# Создаём контекст для хеширования с использованием bcrypt
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

ACCESS_TOKEN_EXPIRE_MINUTES = 30
REFRESH_TOKEN_EXPIRE_DAYS = 7

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="users/token")
oauth2_scheme_optional = OAuth2PasswordBearer(tokenUrl="users/token", auto_error=False)
def hash_password(password: str) -> str:
    """
    Преобразует пароль в хеш с использованием bcrypt.
    """
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Проверяет, соответствует ли введённый пароль сохранённому хешу.
    """
    return pwd_context.verify(plain_password, hashed_password)

def create_access_token(data: dict):
    """
        Создаёт JWT с payload (sub, role, id, exp, iss, aud).
    """
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire, "iss": "mrstore", "aud": "mrstore-api"})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

def create_refresh_token(data: dict):
    """
    Создаёт рефреш-токен с длительным сроком действия.
    """
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
    to_encode.update({"exp": expire, "iss": "mrstore", "aud": "mrstore-api"})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

async def get_current_user(token: str = Depends(oauth2_scheme), db: AsyncSession = Depends(get_async_db)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM], audience="mrstore-api", issuer="mrstore")
        email: str = payload.get("sub")
        if email is None:
            logger.warning(f"Невалидный токен: отсутствует sub")
            raise credentials_exception
    except jwt.ExpiredSignatureError:
        logger.warning("Невалидный токен: истёк срок действия")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token expired. Please login again.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except jwt.InvalidIssuerError:
        logger.warning("Невалидный токен: неверный issuer")
        raise credentials_exception
    except jwt.InvalidAudienceError:
        logger.warning("Невалидный токен: неверный audience")
        raise credentials_exception
    except jwt.PyJWTError:
        logger.warning("Невалидный токен: ошибка декодирования JWT")
        raise credentials_exception

    # Пробуем получить из кэша
    cached = await cache_get_user(email)
    if cached:
        logger.info(f"Пользователь из кэша: {email}")
        return cached

    # Если нет в кэше — берём из БД
    result = await db.scalars(
        select(UserModel).where(UserModel.email == email, UserModel.is_active == True)
    )
    user = result.first()
    if user is None:
        logger.warning(f"Пользователь не найден или неактивен: {email}")
        raise credentials_exception

    # Сохраняем в кэш
    user_dict = {
        "id": user.id,
        "email": user.email,
        "role": user.role,
        "is_active": user.is_active,
    }
    await cache_set_user(email, user_dict)
    logger.info(f"Пользователь из БД и закэширован: {email}")

    # Преобразуем обратно в модель для совместимости
    user.email = user_dict["email"]
    user.role = user_dict["role"]
    user.is_active = user_dict["is_active"]
    return user

async def get_current_seller(current_user: UserModel = Depends(get_current_user)):
    """
    Проверяет, что пользователь имеет роль 'seller' или 'admin'.
    """
    if current_user.role not in ("seller", "admin"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only sellers or admins can perform this action")
    return current_user



async def get_optional_current_user(
    db: AsyncSession = Depends(get_async_db),
    token: str | None = Depends(oauth2_scheme_optional)
):
    """
    Возвращает текущего пользователя если есть токен,
    или None если пользователь не авторизован.
    Не кидает 401 ошибку.
    """
    if not token:
        return None

    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM], audience="mrstore-api", issuer="mrstore")
        email: str = payload.get("sub")
        if email is None:
            return None
    except jwt.PyJWTError:
        return None

    # Пробуем из кэша
    cached = await cache_get_user(email)
    if cached:
        return cached

    # Из БД
    result = await db.scalars(
        select(UserModel).where(UserModel.email == email, UserModel.is_active == True)
    )
    user = result.first()
    if user is None:
        return None

    return user
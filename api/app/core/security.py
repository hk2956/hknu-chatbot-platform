from datetime import datetime, timedelta, timezone

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from passlib.context import CryptContext

from app.core.config import get_settings




security = HTTPBearer()
pwd_context = CryptContext(schemes=["argon2"], deprecated="auto")


def hash_password(password: str) -> str:
    return pwd_context.hash(password)

def verify_password(plain_password: str, password_hash: str) -> bool:
    return pwd_context.verify(plain_password, password_hash)

def create_access_token(data: dict) -> str:
    settings = get_settings()

    payload = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(
        hours = settings.access_token_expire_hours
    )
    payload["exp"] = expire

    return jwt.encode(
        payload,
        settings.secret_key,
        algorithm="HS256",
    )

def decode_access_token(token: str) -> dict | None:
    settings = get_settings()

    try:
        return jwt.decode(
            token,
            settings.secret_key,
            algorithms=["HS256"],
        )

    except JWTError:
        return None


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
) -> dict:
    payload = decode_access_token(credentials.credentials)

    if(not payload or not payload.get("user_id")):
        raise HTTPException(
            status_code=401,
            detail="유효하지 않은 토큰입니다.",
        )

    return payload

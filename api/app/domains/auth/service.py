from fastapi import HTTPException

from app.core.security import (
    create_access_token,
    hash_password,
    verify_password,
)

from app.db.repositories.user_repository import create_user, get_user_by_id
from app.domains.auth.schemas import LoginRequest, RegisterRequest


async def register_user(req: RegisterRequest) -> dict:
    success = await create_user(
        user_id=req.user_id,
        password_hash=hash_password(req.password),
        name = req.name,
        department=req.department,
        role=req.role,
    )

    if not success:
        raise HTTPException(
            status_code=400,
            detail="이미 존재하는 ID입니다."
        )

    return {"message" : "등록 완료"}


async def login_user(req: LoginRequest) -> dict:
    user = await get_user_by_id(req.user_id)

    if(not user or not verify_password(req.password, user["password_hash"])):
        raise HTTPException(
            status_code=401,
            detail="아이디 또는 비밀번호가 틀렸습니다."
        )

    token = create_access_token(
        {
            "user_id" : user["user_id"],
            "name" : user["name"],
            "department" : user["department"],
            "role" : user["role"]
        }
    )

    return {
        "access_token" : token,
        "token_type" : "bearer"
    }

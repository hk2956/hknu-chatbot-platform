from fastapi import APIRouter, Depends

from app.core.security import get_current_user

from app.domains.auth.schemas import LoginRequest, RegisterRequest, TokenResponse, UserResponse
from app.domains.auth.service import login_user, register_user



router = APIRouter(prefix = "/api/auth", tags = ["auth"])


@router.post("/register")
async def register(req: RegisterRequest):
    return await register_user(req)


@router.post("/login", response_model=TokenResponse)
async def login(req: LoginRequest):
    return await login_user(req)


@router.get("/me", response_model=UserResponse)
async def me(user: dict = Depends(get_current_user)):
    return {
        "user_id" : user["user_id"],
        "name" : user["name"],
        "department" : user["department"],
        "role" : user["role"],
    }
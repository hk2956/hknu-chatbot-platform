from fastapi import APIRouter, Depends, HTTPException

from app.core.security import get_current_user
from app.domains.kiosk.schemas import KioskProfileRequest, KioskProfileResponse
from app.domains.kiosk.service import (
    get_all_kiosk_profiles,
    get_profile_for_kiosk,
    save_kiosk_profile,
)

router = APIRouter(prefix="/api/kiosk", tags=["kiosk"])


def _require_admin(user: dict) -> None:
    if user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="관리자만 접근할 수 있습니다.")


@router.get("/profiles")
async def list_profiles(user: dict = Depends(get_current_user)):
    _require_admin(user)
    return await get_all_kiosk_profiles()


@router.put("/profiles/{user_id}", response_model=KioskProfileResponse)
async def put_profile(
    user_id: str,
    req: KioskProfileRequest,
    user: dict = Depends(get_current_user),
):
    _require_admin(user)
    return await save_kiosk_profile(user_id, req)


@router.get("/me/profile", response_model=KioskProfileResponse)
async def my_profile(user: dict = Depends(get_current_user)):
    if user.get("role") != "kiosk":
        raise HTTPException(status_code=403, detail="키오스크 계정만 접근할 수 있습니다.")

    profile = await get_profile_for_kiosk(user["user_id"])

    if profile is None:
        raise HTTPException(status_code=404, detail="키오스크 프로필이 없습니다.")

    return profile

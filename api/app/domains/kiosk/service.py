from fastapi import HTTPException

from app.db.repositories.kiosk_repository import (
    get_kiosk_profile,
    list_kiosk_profiles,
    upsert_kiosk_profile,
)
from app.db.repositories.user_repository import get_user_by_id
from app.domains.kiosk.schemas import KioskProfileRequest


async def save_kiosk_profile(
    user_id: str,
    req: KioskProfileRequest,
) -> dict:
    user = await get_user_by_id(user_id)

    if user is None:
        raise HTTPException(status_code=404, detail="사용자를 찾을 수 없습니다.")

    if user["role"] != "kiosk":
        raise HTTPException(status_code=400, detail="role이 kiosk인 사용자만 등록할 수 있습니다.")

    return await upsert_kiosk_profile(
        user_id=user_id,
        building_id=req.building_id,
        building_name=req.building_name,
        bg_image_url=req.bg_image_url,
        is_active=req.is_active,
    )


async def get_profile_for_kiosk(user_id: str) -> dict | None:
    return await get_kiosk_profile(user_id)


async def get_all_kiosk_profiles() -> list[dict]:
    return await list_kiosk_profiles()

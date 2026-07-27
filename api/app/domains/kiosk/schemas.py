from pydantic import BaseModel, Field


class KioskProfileRequest(BaseModel):
    building_id: int | None = None
    building_name: str | None = Field(default=None, max_length=100)
    bg_image_url: str | None = None
    is_active: bool = True


class KioskProfileResponse(BaseModel):
    user_id: str
    building_id: int | None = None
    building_name: str | None = None
    bg_image_url: str | None = None
    is_active: bool

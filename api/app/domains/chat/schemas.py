from pydantic import BaseModel, model_validator

class ImageItem(BaseModel):
    base64: str
    media_type: str = "image/jpeg"

class ChatRequest(BaseModel):
    message: str = ""
    images: list[ImageItem] | None = None

    @model_validator(mode="after")
    def require_message_or_image(self) -> "ChatRequest":
        self.message = self.message.strip()

        if self.message or self.images:
            return self

        raise ValueError("message 또는 images 중 하나는 필요합니다.")

class ChatMessageResponse(BaseModel):
    role: str
    content: str

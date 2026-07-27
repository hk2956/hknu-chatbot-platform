from typing import Literal

from pydantic import BaseModel, Field

class RegisterRequest(BaseModel):
    user_id : str = Field(min_length=3, max_length=50)
    password : str = Field(min_length=4, max_length=100)
    name : str = Field(min_length=1, max_length=50)
    department : str = Field(min_length=1, max_length=100)
    # Privileged roles are provisioned by an administrator, never by public signup.
    role: Literal["student"] = "student"


class LoginRequest(BaseModel):
    user_id: str
    password: str


class TokenResponse(BaseModel):
    access_token : str
    token_type : str = "bearer"


class UserResponse(BaseModel):
    user_id: str
    name: str
    department: str
    role: str

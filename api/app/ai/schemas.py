from dataclasses import dataclass


@dataclass
class AgentDeps:
    user_id: str
    user_name: str
    department: str
    role: str
    client_type:str
    is_admin: bool
    kiosk_profile: dict | None = None

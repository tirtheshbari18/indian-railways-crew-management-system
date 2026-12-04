from datetime import datetime

from pydantic import BaseModel


class AuditLogRead(BaseModel):
    id: int
    actor_id: int | None
    actor_username: str
    actor_role: str
    action: str
    entity_type: str
    entity_id: str | None
    summary: str
    details_json: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}

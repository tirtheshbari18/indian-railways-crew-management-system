from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class RuleConfigUpdate(BaseModel):
    threshold_value: float | None = Field(default=None, ge=0, le=1000)
    severity: Literal["WARNING", "BLOCK"] | None = None
    is_enabled: bool | None = None
    official_review_note: str | None = Field(default=None, min_length=5, max_length=500)


class RuleConfigRead(BaseModel):
    id: int
    code: str
    name: str
    description: str
    threshold_value: float
    unit: str
    severity: str
    is_enabled: bool
    official_review_note: str
    updated_at: datetime

    model_config = {"from_attributes": True}

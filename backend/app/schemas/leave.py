from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator

LeaveType = Literal["CL", "LAP", "LHAP", "SICK", "TRAINING_LEAVE"]


class LeaveRequestCreate(BaseModel):
    employee_id: int | None = None  # Defaults to logged-in employee for CREW role
    leave_type: LeaveType
    start_date: date
    end_date: date
    reason: str = Field(min_length=4, max_length=500)

    @model_validator(mode="after")
    def validate_dates(self) -> "LeaveRequestCreate":
        if self.end_date < self.start_date:
            raise ValueError("Leave end date cannot be before start date.")
        return self


class LeaveReviewRequest(BaseModel):
    decision: Literal["APPROVED", "REJECTED"]
    review_notes: str | None = Field(default=None, max_length=500)


class LeaveRequestRead(BaseModel):
    id: int
    employee_id: int
    employee_code: str
    employee_name: str
    base_lobby: str
    leave_type: str
    start_date: date
    end_date: date
    days_count: int
    reason: str
    status: str
    review_notes: str | None = None
    reviewed_at: datetime | None = None
    created_at: datetime

    model_config = {"from_attributes": True}

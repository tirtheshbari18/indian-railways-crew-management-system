from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator

DutyType = Literal["RUNNING", "SHUNTING", "STANDBY", "STATION_DUTY", "TRAINING"]
DutyStatus = Literal["SCHEDULED", "SIGNED_ON", "COMPLETED", "CANCELLED"]


class RuleViolation(BaseModel):
    rule_code: str
    rule_name: str
    severity: Literal["WARNING", "BLOCK"]
    message: str
    actual_value: str | None = None
    threshold_value: str | None = None
    official_review_note: str


class RuleValidationResult(BaseModel):
    is_allowed: bool
    has_warnings: bool
    has_blocks: bool
    warnings: list[RuleViolation] = []
    blocks: list[RuleViolation] = []
    disclaimer: str = (
        "Configurable prototype rules only. Must be reviewed against current official "
        "Indian Railways / HOER directives before operational use."
    )


class RosterValidateRequest(BaseModel):
    employee_id: int
    duty_type: DutyType
    base_lobby: str = Field(min_length=2, max_length=40)
    sign_on_station: str = Field(min_length=2, max_length=40)
    sign_off_station: str = Field(min_length=2, max_length=40)
    scheduled_start: datetime
    scheduled_end: datetime
    exclude_roster_id: int | None = None

    @model_validator(mode="after")
    def validate_window(self) -> "RosterValidateRequest":
        if self.scheduled_end <= self.scheduled_start:
            raise ValueError("Scheduled end must be after scheduled start.")
        return self


class DutyRosterCreate(BaseModel):
    duty_code: str = Field(min_length=3, max_length=48)
    employee_id: int
    duty_type: DutyType
    base_lobby: str = Field(min_length=2, max_length=40)
    sign_on_station: str = Field(min_length=2, max_length=40)
    sign_off_station: str = Field(min_length=2, max_length=40)
    scheduled_start: datetime
    scheduled_end: datetime
    train_reference: str | None = Field(default=None, max_length=80)
    notes: str | None = Field(default=None, max_length=1000)
    override_reason: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def validate_window(self) -> "DutyRosterCreate":
        if self.scheduled_end <= self.scheduled_start:
            raise ValueError("Scheduled end must be after scheduled start.")
        return self


class DutyRosterUpdate(BaseModel):
    duty_type: DutyType | None = None
    sign_on_station: str | None = Field(default=None, min_length=2, max_length=40)
    sign_off_station: str | None = Field(default=None, min_length=2, max_length=40)
    scheduled_start: datetime | None = None
    scheduled_end: datetime | None = None
    train_reference: str | None = Field(default=None, max_length=80)
    notes: str | None = Field(default=None, max_length=1000)
    status: DutyStatus | None = None
    override_reason: str | None = Field(default=None, max_length=500)


class SignOnRequest(BaseModel):
    actual_sign_on: datetime | None = None
    notes: str | None = Field(default=None, max_length=500)


class SignOffRequest(BaseModel):
    actual_sign_off: datetime | None = None
    notes: str | None = Field(default=None, max_length=500)


class DutyRosterRead(BaseModel):
    id: int
    duty_code: str
    employee_id: int
    employee_code: str
    employee_name: str
    crew_category: str
    duty_type: str
    base_lobby: str
    sign_on_station: str
    sign_off_station: str
    scheduled_start: datetime
    scheduled_end: datetime
    actual_sign_on: datetime | None = None
    actual_sign_off: datetime | None = None
    duration_hours: float
    status: str
    train_reference: str | None = None
    notes: str | None = None
    rule_warnings: list[RuleViolation] = []
    override_reason: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}

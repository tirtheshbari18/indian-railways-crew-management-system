from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator

QualType = Literal["TRACTION", "ROUTE_LRD", "MEDICAL_PME", "SAFETY_REFRESHER", "SIGNALLING"]
CrewCategory = Literal["LP", "ALP", "GUARD", "CONTROLLER"]
EmployeeStatus = Literal["ACTIVE", "ON_LEAVE", "TRAINING_HOLD", "INACTIVE"]


class QualificationBase(BaseModel):
    qual_type: QualType
    title: str = Field(min_length=3, max_length=160)
    code: str = Field(min_length=2, max_length=48)
    issued_at: date
    expires_at: date
    issuing_authority: str = Field(
        default="Demo Zonal Training Centre (Synthetic)", min_length=3, max_length=120
    )
    notes: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def validate_dates(self) -> "QualificationBase":
        if self.expires_at < self.issued_at:
            raise ValueError("Expiry date cannot be earlier than issued date.")
        return self


class QualificationCreate(QualificationBase):
    pass


class QualificationUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=160)
    expires_at: date | None = None
    issuing_authority: str | None = Field(default=None, min_length=3, max_length=120)
    notes: str | None = Field(default=None, max_length=500)


class QualificationRead(QualificationBase):
    id: int
    employee_id: int
    status: str  # VALID, EXPIRING_SOON, EXPIRED
    days_remaining: int
    created_at: datetime

    model_config = {"from_attributes": True}


class EmployeeBase(BaseModel):
    employee_code: str = Field(min_length=3, max_length=32)
    full_name: str = Field(min_length=2, max_length=120)
    designation: str = Field(min_length=2, max_length=80)
    crew_category: CrewCategory
    base_lobby: str = Field(min_length=2, max_length=40)
    division_code: str = Field(min_length=2, max_length=32)
    traction_badge: str = Field(default="ELECTRIC", min_length=2, max_length=32)
    medical_category: str = Field(default="A1", min_length=2, max_length=16)
    status: EmployeeStatus = "ACTIVE"
    phone: str | None = Field(default=None, max_length=32)
    email: str | None = Field(default=None, max_length=120)
    emergency_contact: str | None = Field(default=None, max_length=120)
    date_of_joining: date | None = None


class EmployeeCreate(EmployeeBase):
    user_id: int | None = None


class EmployeeUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    designation: str | None = Field(default=None, min_length=2, max_length=80)
    crew_category: CrewCategory | None = None
    base_lobby: str | None = Field(default=None, min_length=2, max_length=40)
    division_code: str | None = Field(default=None, min_length=2, max_length=32)
    traction_badge: str | None = Field(default=None, min_length=2, max_length=32)
    medical_category: str | None = Field(default=None, min_length=2, max_length=16)
    status: EmployeeStatus | None = None
    phone: str | None = Field(default=None, max_length=32)
    email: str | None = Field(default=None, max_length=120)
    emergency_contact: str | None = Field(default=None, max_length=120)


class EmployeeRead(BaseModel):
    id: int
    employee_code: str
    user_id: int | None
    full_name: str
    designation: str
    crew_category: str
    base_lobby: str
    division_code: str
    traction_badge: str
    medical_category: str
    status: str
    phone: str | None = None
    email: str | None = None
    emergency_contact: str | None = None
    pii_masked: bool = True
    date_of_joining: date | None = None
    is_demo_record: bool
    expiring_qualifications_count: int = 0
    expired_qualifications_count: int = 0
    hours_last_14_days: float = 0.0
    rest_hours_since_last_duty: float | None = None
    availability_flag: str = "AVAILABLE"

    model_config = {"from_attributes": True}


class EmployeeDetailRead(EmployeeRead):
    qualifications: list[QualificationRead] = []

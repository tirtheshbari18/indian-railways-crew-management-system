
from pydantic import BaseModel


class LobbyAvailability(BaseModel):
    base_lobby: str
    total_crew: int
    available_crew: int
    signed_on_crew: int
    on_leave_crew: int
    training_hold_crew: int


class DashboardSummary(BaseModel):
    total_employees: int
    active_employees: int
    signed_on_duties: int
    scheduled_duties_next_48h: int
    pending_leave_requests: int
    expiring_qualifications: int
    expired_qualifications: int
    duties_with_rule_warnings: int
    lobby_breakdown: list[LobbyAvailability]
    prototype_notice: str


class CrewHoursReportRow(BaseModel):
    employee_id: int
    employee_code: str
    full_name: str
    crew_category: str
    base_lobby: str
    completed_duties: int
    scheduled_duties: int
    total_duty_hours: float
    hours_last_14_days: float
    warning_duties_count: int


class TrainingComplianceRow(BaseModel):
    employee_id: int
    employee_code: str
    full_name: str
    base_lobby: str
    qual_type: str
    title: str
    code: str
    expires_at: str
    status: str
    days_remaining: int


class ImportResult(BaseModel):
    created_count: int
    skipped_count: int
    errors: list[str] = []

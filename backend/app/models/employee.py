from datetime import UTC, date, datetime

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Employee(Base):
    __tablename__ = "employees"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    employee_code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    user_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), unique=True, nullable=True
    )
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    designation: Mapped[str] = mapped_column(String(80), nullable=False)
    crew_category: Mapped[str] = mapped_column(String(32), index=True, nullable=False)  # LP, ALP, GUARD, CONTROLLER
    base_lobby: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    division_code: Mapped[str] = mapped_column(String(32), nullable=False)
    traction_badge: Mapped[str] = mapped_column(String(32), default="ELECTRIC", nullable=False)
    medical_category: Mapped[str] = mapped_column(String(16), default="A1", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="ACTIVE", index=True, nullable=False)

    # Personal contact fields - subject to RBAC masking in API responses
    phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    email: Mapped[str | None] = mapped_column(String(120), nullable=True)
    emergency_contact: Mapped[str | None] = mapped_column(String(120), nullable=True)

    date_of_joining: Mapped[date | None] = mapped_column(Date, nullable=True)
    is_demo_record: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        nullable=False,
    )

    user = relationship("User", back_populates="employee")
    qualifications = relationship(
        "Qualification", back_populates="employee", cascade="all, delete-orphan"
    )
    rosters = relationship(
        "DutyRoster", back_populates="employee", cascade="all, delete-orphan"
    )
    leave_requests = relationship(
        "LeaveRequest", back_populates="employee", cascade="all, delete-orphan"
    )


class Qualification(Base):
    __tablename__ = "qualifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    employee_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("employees.id", ondelete="CASCADE"), index=True, nullable=False
    )
    qual_type: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    # TRACTION, ROUTE_LRD, MEDICAL_PME, SAFETY_REFRESHER, SIGNALLING
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    code: Mapped[str] = mapped_column(String(48), nullable=False)
    issued_at: Mapped[date] = mapped_column(Date, nullable=False)
    expires_at: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    issuing_authority: Mapped[str] = mapped_column(
        String(120), default="Demo Zonal Training Centre (Synthetic)", nullable=False
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )

    employee = relationship("Employee", back_populates="qualifications")

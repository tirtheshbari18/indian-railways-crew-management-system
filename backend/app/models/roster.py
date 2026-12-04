from datetime import UTC, datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class DutyRoster(Base):
    __tablename__ = "duty_rosters"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    duty_code: Mapped[str] = mapped_column(String(48), index=True, nullable=False)
    employee_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("employees.id", ondelete="CASCADE"), index=True, nullable=False
    )
    duty_type: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    # RUNNING, SHUNTING, STANDBY, STATION_DUTY, TRAINING
    base_lobby: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    sign_on_station: Mapped[str] = mapped_column(String(40), nullable=False)
    sign_off_station: Mapped[str] = mapped_column(String(40), nullable=False)

    scheduled_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    scheduled_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    actual_sign_on: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    actual_sign_off: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    status: Mapped[str] = mapped_column(String(24), default="SCHEDULED", index=True, nullable=False)
    # SCHEDULED, SIGNED_ON, COMPLETED, CANCELLED
    train_reference: Mapped[str | None] = mapped_column(String(80), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    rule_warnings_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    override_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_by_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        nullable=False,
    )

    employee = relationship("Employee", back_populates="rosters")

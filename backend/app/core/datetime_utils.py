from datetime import UTC, date, datetime


def ensure_utc(dt: datetime | None) -> datetime | None:
    """Normalize a datetime to timezone-aware UTC (handles SQLite naive datetimes)."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def utc_now() -> datetime:
    return datetime.now(UTC)


def compute_qualification_status(expires_at: date, reference_date: date | None = None) -> str:
    """Return VALID, EXPIRING_SOON (<=30 days), or EXPIRED based on expiry date."""
    today = reference_date or date.today()
    days_left = (expires_at - today).days
    if days_left < 0:
        return "EXPIRED"
    if days_left <= 30:
        return "EXPIRING_SOON"
    return "VALID"

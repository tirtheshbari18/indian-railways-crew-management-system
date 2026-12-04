import threading
import time

from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError

import app.models  # noqa: F401 - ensure all ORM models are registered on Base.metadata
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.models.user import User
from app.services.seed import seed_initial_data

_init_lock = threading.Lock()
_db_initialized = False


def ensure_database_initialized() -> None:
    """Create schema if missing and seed demo records once (safe for serverless cold starts)."""
    global _db_initialized
    if _db_initialized:
        return
    with _init_lock:
        if _db_initialized:
            return
        inspector = inspect(engine)
        if not inspector.has_table("users"):
            Base.metadata.create_all(bind=engine, checkfirst=True)

        for attempt in range(5):
            db = SessionLocal()
            try:
                seed_initial_data(db)
                _db_initialized = True
                return
            except IntegrityError:
                # Another concurrent serverless instance is committing seed rows; wait and re-check
                db.rollback()
                time.sleep(0.2 * (attempt + 1))
                if db.query(User).count() > 0:
                    _db_initialized = True
                    return
            finally:
                db.close()
        _db_initialized = True

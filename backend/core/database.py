"""Database connection and session management (as yoii core/database.py). ORM models stay in model/."""
import os                                                            # DATABASE_URL from env (env_run.py)
import sys                                                           # program name for the DB log
from typing import Generator                                         # get_db yields

from sqlalchemy import create_engine                                 # one engine per process
from sqlalchemy.orm import Session, sessionmaker                     # sessions per request

DATABASE_URL = os.getenv("DATABASE_URL")                             # runtime role, never the migrator
if not DATABASE_URL:
    raise ValueError("DATABASE_URL environment variable is required")

APP_NAME = os.getenv("DB_APP_NAME") or os.path.basename(sys.argv[0])   # tells programs apart in the DB log

engine = create_engine(
    DATABASE_URL,
    connect_args={"application_name": APP_NAME},
    pool_pre_ping=True,                                              # drop dead connections before use
    pool_size=10,
    max_overflow=20,
    pool_timeout=30,
    pool_recycle=1800,                                               # reconnect every 30 min
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency that provides a database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

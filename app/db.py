"""Database setup. Any SQLAlchemy-supported relational database works via DATABASE_URL."""
import os
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

# Examples :
#   sqlite:///./transcriptions.db                        (default, zero setup)
#   postgresql+psycopg2://user:pass@localhost:5432/stt   (PostgreSQL)
#   mysql+pymysql://user:pass@localhost:3306/stt         (MySQL)
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./transcriptions.db")

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    """FastAPI dependency: one database session per request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

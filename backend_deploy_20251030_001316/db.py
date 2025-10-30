from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
import os

DATABASE_URL = os.getenv("DATABASE_URL") or "sqlite:///./roses.db"

# If a MySQL URL is provided it should look like: mysql+pymysql://user:pass@host/dbname
# For sqlite the default "check_same_thread" arg is required; for MySQL it is not.
engine = create_engine(
	DATABASE_URL,
	connect_args={} if DATABASE_URL.startswith("mysql") else {"check_same_thread": False},
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

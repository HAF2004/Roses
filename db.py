from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, declarative_base
from sqlalchemy.exc import SQLAlchemyError
import os
import logging
from typing import Optional

# Database configuration
DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    if os.getenv("ENVIRONMENT", "development").lower() == "production":
        raise RuntimeError(
            "DATABASE_URL environment variable must be set in production"
        )
    DATABASE_URL = "sqlite:///./roses.db"
    logging.warning("DATABASE_URL not set, using SQLite database")

def create_db_engine(url: str):
    """Create database engine with proper configuration and connection pooling"""
    try:
        connect_args = {} if url.startswith("mysql") else {"check_same_thread": False}
        engine = create_engine(
            url,
            connect_args=connect_args,
            pool_pre_ping=True,  # Enable automatic reconnection
            pool_recycle=3600,   # Recycle connections after 1 hour
            pool_size=5,         # Maximum number of connections
            max_overflow=10      # Maximum number of connections that can be created beyond pool_size
        )
        
        # Test connection
        with engine.connect() as conn:
            conn.execute("SELECT 1")
            
        return engine
    except SQLAlchemyError as e:
        logging.error(f"Failed to create database engine: {str(e)}")
        raise RuntimeError(f"Database connection failed: {str(e)}")

# Create engine
engine = create_db_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# Add event listener for connection errors
@event.listens_for(engine, "engine_connect")
def ping_connection(connection, branch):
    if branch:
        return

    try:
        connection.scalar("""SELECT 1""")
    except Exception as e:
        logging.error(f"Database connection error: {str(e)}")
        connection.invalidate()
        raise

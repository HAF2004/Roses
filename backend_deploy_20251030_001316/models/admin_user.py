from sqlalchemy import Column, String, DateTime
from sqlalchemy.sql import func
from db import Base

class AdminUser(Base):
    __tablename__ = "admin_users"
    id = Column(String(36), primary_key=True, index=True)
    username = Column(String(255), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    created_at = Column(DateTime, nullable=True, server_default=func.now())
    last_modified = Column(DateTime, nullable=True, server_default=func.now(), onupdate=func.now())
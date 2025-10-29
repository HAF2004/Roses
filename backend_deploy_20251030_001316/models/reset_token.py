from sqlalchemy import Column, String, DateTime
from sqlalchemy.sql import func
from db import Base

class ResetToken(Base):
    __tablename__ = "reset_tokens"
    id = Column(String(36), primary_key=True, index=True)
    token_hash = Column(String(128), index=True, nullable=False)
    username = Column(String(256), index=True, nullable=False)
    expires_at = Column(String(64), nullable=False)
    created_at = Column(String(64), nullable=False)
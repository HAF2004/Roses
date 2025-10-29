from sqlalchemy import Column, String, DateTime, Text
from sqlalchemy.sql import func
from db import Base

class Memory(Base):
    __tablename__ = "memories"
    
    id = Column(String(36), primary_key=True, index=True)
    title = Column(String(512), nullable=True)
    description = Column(Text, nullable=True)
    image_url = Column(String(1024), nullable=True)
    link = Column(String(1024), nullable=True)
    created_at = Column(String(64), nullable=True)
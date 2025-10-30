from sqlalchemy import Column, String, DateTime, Text, event
from sqlalchemy.sql import func
from db import Base
from datetime import datetime

class Memory(Base):
    __tablename__ = "memories"
    
    id = Column(String(36), primary_key=True, index=True)
    title = Column(String(512), nullable=False)
    description = Column(Text, nullable=False)
    image_url = Column(String(1024), nullable=True)
    link = Column(String(1024), nullable=True)
    created_at = Column(DateTime, nullable=False, server_default=func.now())
    updated_at = Column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now())

    def to_dict(self):
        """Convert model to dictionary with ISO format dates for JSON serialization"""
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "image_url": self.image_url,
            "link": self.link,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None
        }

@event.listens_for(Memory, 'before_update')
def receive_before_update(mapper, connection, target):
    """Update the updated_at timestamp on any update"""
    target.updated_at = datetime.utcnow()
    updated_at = Column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now())
from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column
from app.db.session import Base
import uuid

def generate_uuid() -> str:
    return str(uuid.uuid4())

class Memory(Base):
    __tablename__ = "memories"

    id: Mapped[str] = mapped_column(
        String(36), 
        primary_key=True, 
        default=generate_uuid,
        index=True
    )
    title: Mapped[str | None] = mapped_column(
        String(512), 
        nullable=True
    )
    description: Mapped[str | None] = mapped_column(
        Text, 
        nullable=True
    )
    image_url: Mapped[str | None] = mapped_column(
        String(1024), 
        nullable=True
    )
    link: Mapped[str | None] = mapped_column(
        String(1024), 
        nullable=True
    )
    created_at: Mapped[str | None] = mapped_column(
        String(64), 
        nullable=True
    )
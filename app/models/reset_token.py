from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column
from app.db.session import Base
import uuid

def generate_uuid() -> str:
    return str(uuid.uuid4())

class ResetToken(Base):
    __tablename__ = "reset_tokens"

    id: Mapped[str] = mapped_column(
        String(36), 
        primary_key=True, 
        default=generate_uuid,
        index=True
    )
    token_hash: Mapped[str] = mapped_column(
        String(128), 
        nullable=False,
        index=True
    )
    username: Mapped[str] = mapped_column(
        String(256), 
        nullable=False,
        index=True
    )
    expires_at: Mapped[str] = mapped_column(
        String(64), 
        nullable=False
    )
    created_at: Mapped[str] = mapped_column(
        String(64), 
        nullable=False
    )
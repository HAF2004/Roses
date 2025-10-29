from pydantic import BaseModel, Field, field_validator
from typing import Optional
from datetime import datetime

class MemoryBase(BaseModel):
    title: str
    description: str
    image_url: Optional[str] = None
    link: Optional[str] = None

    @field_validator('title')
    def validate_title(cls, v):
        if not v or not v.strip():
            raise ValueError('Title cannot be empty')
        return v.strip()

    @field_validator('description')
    def validate_description(cls, v):
        if not v or not v.strip():
            raise ValueError('Description cannot be empty')
        return v.strip()

    @field_validator('image_url')
    def validate_image_url(cls, v):
        if v is None or v == "":
            return None
        return v.strip()

    @field_validator('link')
    def validate_link(cls, v):
        if v is None or v == "":
            return None
        return v.strip()

    class Config:
        json_schema_extra = {
            "example": {
                "title": "My Memory",
                "description": "A great memory",
                "image_url": "/uploads/image.jpg",
                "link": "https://example.com"
            }
        }

class MemoryCreate(MemoryBase):
    pass

class Memory(MemoryBase):
    id: str
    created_at: str
    updated_at: str

    class Config:
        from_attributes = True
from datetime import datetime, timezone
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator

Language = Literal["auto", "hi", "en", "hinglish"]


class TranscriptionIn(BaseModel):
    title: str = Field(default="", max_length=200)
    text: str = Field(max_length=100_000)
    language: Language = "auto"
    duration_seconds: float = Field(default=0.0, ge=0, le=86_400)
    source: Literal["live", "manual"] = "manual"

    @field_validator("title", "text")
    @classmethod
    def strip(cls, v: str) -> str:
        return v.strip()

    @field_validator("text")
    @classmethod
    def not_blank(cls, v: str) -> str:
        if not v:
            raise ValueError("Transcript text cannot be empty")
        return v


class TranscriptionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    text: str
    language: str
    duration_seconds: float
    source: str
    created_at: datetime
    updated_at: datetime

    @field_serializer("created_at", "updated_at")
    def as_utc(self, value: datetime) -> str:
        # Stored as UTC; mark it so browsers convert to local time correctly.
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.isoformat()


class TranscriptionPage(BaseModel):
    items: list[TranscriptionOut]
    total: int

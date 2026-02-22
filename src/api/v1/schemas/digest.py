"""Digest settings Pydantic schemas."""

from pydantic import BaseModel


class DigestSettings(BaseModel):
    frequency: str = "disabled"  # weekly, monthly, disabled
    day_of_week: int = 0  # 0=Monday
    recipients: list[str] = []  # user IDs or role names
    last_sent_at: str | None = None


class DigestSettingsUpdate(BaseModel):
    frequency: str | None = None
    day_of_week: int | None = None
    recipients: list[str] | None = None

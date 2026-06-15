"""Pydantic models for Brand Monthly Context resource."""
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class BrandContextUpsert(BaseModel):
    """Payload for creating or updating a brand's monthly context."""
    highlights: Optional[str] = Field(
        default=None,
        description="Free text about what's happening this month — launches, campaigns, awards, projects."
    )
    campaign_name: Optional[str] = Field(
        default=None,
        description="Optional name for the active campaign or promotion."
    )
    campaign_description: Optional[str] = Field(
        default=None,
        description="Optional description of the campaign's goals and messaging."
    )
    max_posts_about_this: int = Field(
        default=2,
        ge=1,
        le=5,
        description="Max number of posts (out of total) that should reference this context. 1-5."
    )
    note: Optional[str] = Field(
        default=None,
        description="Optional note to record alongside this save in the edit history."
    )


class BrandContextResponse(BaseModel):
    """Full monthly context object returned by the API."""
    id: str
    brand_id: str
    month: int
    year: int
    sequence_number: int
    highlights: Optional[str]
    campaign_name: Optional[str]
    campaign_description: Optional[str]
    max_posts_about_this: int
    created_at: datetime
    updated_at: datetime


class BrandContextHistoryItem(BaseModel):
    """A single entry in the monthly context edit history."""
    id: str
    context_id: str
    brand_id: str
    month: int
    year: int
    highlights_snapshot: Optional[str]
    campaign_name_snapshot: Optional[str]
    campaign_description_snapshot: Optional[str]
    max_posts_about_this_snapshot: Optional[int]
    note: Optional[str]
    saved_at: datetime

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field

class BrandKeyDateBase(BaseModel):
    title: str = Field(..., description="Name of the milestone/event")
    description: Optional[str] = Field(None, description="Context for the AI")
    date_type: str = Field(..., description="'annual' or 'one_time'")
    month: int = Field(..., ge=1, le=12)
    day: int = Field(..., ge=1, le=31)
    year: Optional[int] = Field(None, description="Required if one_time")
    founding_year: Optional[int] = Field(None, description="Used to calculate ordinal for annual anniversaries")
    importance: str = Field("medium", description="high, medium, low")
    auto_schedule: bool = Field(False, description="If true, always schedule a post on this date")
    post_type_hint: Optional[str] = Field(None, description="e.g. reel, carousel")
    content_angle: Optional[str] = Field(None, description="Suggested angle for the AI")

class BrandKeyDateCreate(BrandKeyDateBase):
    pass

class BrandKeyDateUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    date_type: Optional[str] = None
    month: Optional[int] = Field(None, ge=1, le=12)
    day: Optional[int] = Field(None, ge=1, le=31)
    year: Optional[int] = None
    founding_year: Optional[int] = None
    importance: Optional[str] = None
    auto_schedule: Optional[bool] = None
    post_type_hint: Optional[str] = None
    content_angle: Optional[str] = None

class BrandKeyDateResponse(BrandKeyDateBase):
    id: str
    brand_id: str
    created_at: datetime

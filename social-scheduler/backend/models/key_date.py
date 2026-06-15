from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime

class BrandKeyDateCreate(BaseModel):
    title: str = Field(..., description="Name of the key date event (e.g. Store Opening)")
    description: Optional[str] = None
    date_type: str = Field(..., description="'annual' or 'one_time'")
    month: int = Field(..., ge=1, le=12)
    day: int = Field(..., ge=1, le=31)
    year: Optional[int] = None
    founding_year: Optional[int] = None
    importance: str = Field(default="medium", description="high, medium, low")
    auto_schedule: int = Field(default=1)
    post_type_hint: Optional[str] = None
    content_angle: Optional[str] = None

class BrandKeyDateResponse(BrandKeyDateCreate):
    id: str
    brand_id: str
    created_at: datetime

from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import date

class CampaignGenerateRequest(BaseModel):
    brand_id: str
    name: str = Field(..., description="Name of the campaign (e.g., 'Summer Drop')")
    launch_date: str = Field(..., description="Target launch date in YYYY-MM-DD")
    duration_days: int = Field(
        default=14,
        ge=7, le=14,
        description="Number of days the campaign leads up to the launch date (between 7 and 14)"
    )
    objective_description: str = Field(..., description="The objective and description of the campaign")
    platforms: List[str] = Field(
        default=["Instagram", "LinkedIn", "Facebook"],
        description="Target platforms for the campaign posts"
    )
    creativity_level: int = Field(
        default=0,
        ge=0, le=5,
        description="Creativity level from 0 to 5, mapping to AI temperature"
    )
    voice_formality: Optional[int] = Field(None, ge=1, le=10, description="Override brand formality")
    voice_humor: Optional[int] = Field(None, ge=1, le=10, description="Override brand humor")
    voice_boldness: Optional[int] = Field(None, ge=1, le=10, description="Override brand boldness")

class CampaignBriefResponse(BaseModel):
    id: str
    brand_id: str
    name: str
    launch_date: str
    duration_days: int
    objective_description: str
    created_at: str
